from io import BytesIO
from pathlib import Path
import sqlite3

import numpy as np
import pytest
from PIL import Image

from backend.ai.general import Region, bounded_region, label_matches
from backend.app import create_app
from backend.extensions import db
from backend.general_inspection import process_next
from backend.models import GeneralSession
from backend import general_inspection
from scripts.benchmark_general_real import detector_metrics, localization
from .test_sprint import png
from .test_workflow import create_batch, create_supplier

PREFIX = "/api/inspection-sessions/general"


def submit(client, mode="single", files=None, **kwargs):
    return client.post("/api/inspection-sessions", data={
        "inspection_mode": "general", "mode": mode,
        "files": files or [(png(), "specimen.png")], **kwargs,
    })


def process(app):
    with app.app_context():
        assert process_next()


@pytest.fixture(autouse=True)
def isolated_models(app, tmp_path):
    app.config["GENERAL_MODEL_FOLDER"] = tmp_path / "unused-models"


class FakeWinClip:
    checkpoint = "fixture-checkpoint"

    def __init__(self, directory, prompt, references):
        self.references = len(references)

    def predict(self, image):
        return 0.4, np.full((8, 8), 0.4, dtype=np.float32), 3.5


def test_unknown_products_and_missing_weights(client, app):
    submitted = submit(client)
    assert submitted.status_code == 202
    run = submitted.json
    assert run["batch_id"] is None
    assert run["inspection_mode"] == "general"
    process(app)
    done = client.get(f"{PREFIX}/{run['id']}").json
    assert done["status"] == "completed"
    assert done["unsupported"] == 1 and done["successfully_inspected"] == 0
    item = done["frames"][0]["observations"][0]
    assert item["triage"] == "unsupported" and item["raw_anomaly_score"] is None
    assert item["threshold"] is None and item["heatmap_url"] is None
    assert "weights are missing" in item["error"]
    assert client.get(f"{PREFIX}/{run['id']}/evidence/../qualityvision.db").status_code == 404
    assert client.get(f"{PREFIX}/{run['id']}/evidence/crop-99-99.png").status_code == 404


def test_received_batch_without_ready_profile_and_distinct_reviews(app, client, monkeypatch):
    monkeypatch.setattr(general_inspection, "WinClip", FakeWinClip)
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])
    assert submit(client, batch_id=str(batch["id"])).status_code == 409
    base = f"/api/batches/{batch['id']}/status"
    assert client.patch(base, json={"delivery_status": "In transit"}).status_code == 200
    assert client.patch(base, json={"delivery_status": "Received", "actual_quantity": 2}).status_code == 200
    with app.app_context():
        from backend.models import Batch
        db.session.get(Batch, batch["id"]).product_id = None
        db.session.commit()
    response = submit(client, batch_id=str(batch["id"]), references=[(png(3), "normal.png")])
    assert response.status_code == 202
    run_id = response.json["id"]
    process(app)
    done = client.get(f"{PREFIX}/{run_id}").json
    frame = done["frames"][0]
    item = frame["observations"][0]
    assert done["reference_count"] == 1 and done["uncertain"] == 1
    assert done["successfully_inspected"] == 1 and done["suspected_damage"] == 0
    assert item["raw_anomaly_score"] == 0.4 and item["threshold"] is None
    assert item["detector_confidence"] is None and item["manual_decision"] == "Pending"
    for path in (frame["original_url"], frame["annotated_url"], item["crop_url"], item["heatmap_url"], item["raw_map_url"]):
        assert client.get(path).status_code == 200
    review = f"{PREFIX}/{run_id}/observations/{item['id']}"
    assert client.patch(review, json={"manual_decision": "Rejected"}).status_code == 409
    assert client.patch(review, json={"manual_decision": "Rejected", "notes": "Visible fixture damage"}).status_code == 200
    report = client.get(f"{PREFIX}/{run_id}/report.json")
    assert "attachment" in report.headers["Content-Disposition"]
    assert report.json["human_confirmed_defects"] == 1 and report.json["suspected_damage"] == 0
    batch_report = client.get(f"/api/reports/batch/{batch['id']}").json
    assert batch_report["summary"]["total_inspections"] == 0
    assert batch_report["general_sessions"][0]["uncertain"] == 1


def test_real_boxes_from_detector_contract_and_fallback_labels(app, client, monkeypatch):
    class TestDetector:
        def detect(self, image, prompt):
            assert prompt == "bottle"
            return [Region((8, 6, 48, 60), "bottle", 0.9, "detector-test-double")]

    monkeypatch.setattr(general_inspection, "load_detector", lambda *args: TestDetector())
    monkeypatch.setattr(general_inspection, "WinClip", FakeWinClip)
    group = submit(client, "group", object_description="bottle").json
    grid = submit(client, "group", layout="grid", rows="1", columns="2").json
    process(app)
    process(app)
    result = client.get(f"{PREFIX}/{group['id']}").json
    assert result["detected"] == result["successfully_inspected"] == 1
    detected = result["frames"][0]["observations"][0]
    assert detected["box"] == [8 / 128, 6 / 96, 48 / 128, 60 / 96]
    assert detected["detector_confidence"] == 0.9 and detected["raw_anomaly_score"] == 0.4
    manual = client.get(f"{PREFIX}/{grid['id']}").json
    assert manual["detected"] == 0 and manual["uncertain"] == 2
    assert all(item["region_type"] == "manual_grid" for item in manual["frames"][0]["observations"])


def test_detector_no_detection_result_has_no_box(app, client, monkeypatch):
    class EmptyDetector:
        def detect(self, image, prompt):
            return []

    monkeypatch.setattr(general_inspection, "load_detector", lambda *args: EmptyDetector())
    run = submit(client, "group").json
    process(app)
    done = client.get(f"{PREFIX}/{run['id']}").json
    assert done["detected"] == done["successfully_inspected"] == 0
    item = done["frames"][0]["observations"][0]
    assert item["triage"] == "unsupported" and item["box"] is None
    assert item["crop_url"] is None and item["detector_confidence"] is None


def create_video(path, frame_count):
    import cv2

    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (128, 96))
    assert writer.isOpened()
    try:
        for i in range(frame_count):
            frame = np.asarray(Image.open(png(i)))
            writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    finally:
        writer.release()


def test_video_resume_is_incremental_after_cancellation(app, client, tmp_path, monkeypatch):
    monkeypatch.setattr(general_inspection, "WinClip", FakeWinClip)
    path = tmp_path / "video.avi"
    create_video(path, 11)
    with path.open("rb") as video:
        request = submit(client, "video", files=[(video, path.name)], layout="grid", rows="1", columns="1")
    assert request.status_code == 202, request.get_json()
    run_id = request.json["id"]
    assert request.json["total_frames"] == 3 and request.json["frames"] == []
    cancel = client.post(f"{PREFIX}/{run_id}/cancel")
    assert cancel.status_code == 200
    assert client.get(f"{PREFIX}/{run_id}").json["status"] == "cancelled"
    assert client.post(f"{PREFIX}/{run_id}/resume").json["status"] == "queued"
    assert client.post(f"{PREFIX}/{run_id}/resume").json["status"] == "queued"
    with app.app_context():
        # Simulate a worker stopping after persistent frame sampling.
        run = db.session.get(GeneralSession, run_id)
        run.status = "running"
        general_inspection.stage_video(run, general_inspection.work_folder(run_id))
    process(app)
    done = client.get(f"{PREFIX}/{run_id}").json
    assert done["status"] == "completed" and done["successfully_inspected"] == 3
    assert [frame["timestamp_ms"] for frame in done["frames"]] == [0, 1000, 2000]
    assert client.post(f"{PREFIX}/{run_id}/resume").status_code == 409
    assert len({obs["id"] for frame in done["frames"] for obs in frame["observations"]}) == 3


def test_bad_media_and_limits(client, tmp_path):
    assert submit(client, files=[(BytesIO(b"bad"), "bad.png")]).status_code == 400
    assert submit(client, "video", files=[(BytesIO(b"bad"), "bad.avi")]).status_code == 400
    assert submit(client, "video", fps="NaN").status_code == 400
    assert submit(client, "group", detector="grounding_dino").status_code == 400
    assert submit(client, references=[(png(i), f"{i}.png") for i in range(5)]).status_code == 400
    path = tmp_path / "too-long.avi"
    create_video(path, 101)
    with path.open("rb") as video:
        assert submit(client, "video", files=[(video, path.name)]).status_code == 400


def test_additive_migration_preserves_v2_rows(app, client):
    batch = create_batch(client, create_supplier(client)["id"])
    config = dict(app.config)
    path = Path(config["SQLALCHEMY_DATABASE_URI"].removeprefix("sqlite:///"))
    with sqlite3.connect(path) as connection:
        for table in ("general_observations", "general_frames", "general_sessions"):
            connection.execute(f"DROP TABLE {table}")
        rows = connection.execute("SELECT * FROM batches").fetchall()
    upgraded = create_app(config)
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT * FROM batches").fetchall() == rows
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    with upgraded.app_context():
        assert db.session.get(GeneralSession, batch["id"]) is None


def test_detection_and_benchmark_matching():
    assert label_matches("sports ball", "blue sports ball")
    assert not label_matches("bottle", "metal tray")
    assert bounded_region((10, 10, 11, 12), (100, 100), "bottle", 0.8, "test") is None
    result = detector_metrics(
        [{"label": "bottle", "box": [0, 0, 0.5, 0.5], "confidence": 0.9},
         {"label": "cup", "box": [0, 0, 0.5, 0.5], "confidence": 0.8}],
        [{"label": "bottle", "box": [0, 0, 0.5, 0.5]},
         {"label": "box", "box": [0.5, 0.5, 1, 1]}],
    )
    assert result == {"tp": 1, "fp": 1, "fn": 1}
    values = np.zeros((4, 4))
    values[:2, :2] = 1
    assert localization(values, [[0, 0, 0.5, 0.5]], 0.5) == 1
