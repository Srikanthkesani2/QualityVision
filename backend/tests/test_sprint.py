from datetime import date
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4
from zipfile import ZipFile

import pytest
from PIL import Image, ImageDraw

from backend.compute import compute_slot
from backend.extensions import db
from backend.models import ModelProfile
from backend.routes import inspections
from backend.app import create_app
from scripts.backup_local import create_backup, extract_verified, restore_backup
from .test_workflow import create_batch, create_supplier, receive_batch


def png(index=0):
    image = Image.new("RGB", (128, 96), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((24 + index % 12, 22, 52, 63), fill=(index * 3 % 255, 0, 10))
    draw.rectangle((80, 20, 105, 57), fill="navy")
    stream = BytesIO()
    image.save(stream, "PNG")
    stream.seek(0)
    return stream


def session_upload(client, batch, mode, files, **fields):
    return client.post("/api/inspection-sessions", data={
        "batch_id": str(batch["id"]), "mode": mode, "files": files, **fields,
    })


def advance(client, session, item):
    return client.post(f"/api/inspection-sessions/{session['id']}/advance", json={"item_id": item["id"]})


@pytest.fixture
def received(client):
    batch = create_batch(client, create_supplier(client)["id"])
    receive_batch(client, batch["id"])
    return batch


def test_qr_receipt_and_analytics(client):
    batch = create_batch(client, create_supplier(client)["id"])
    qr = client.get(batch["qr_url"])
    assert qr.status_code == 200 and qr.mimetype == "image/png"
    decoded = client.post("/api/batches/qr/decode", data={"image": (BytesIO(qr.data), "qr.png")})
    assert decoded.get_json()["id"] == batch["id"]
    url = f"/api/batches/{batch['id']}/status"
    assert client.patch(url, json={"delivery_status": "In transit"}).status_code == 200
    for value in (None, -1, 1.5, True):
        assert client.patch(url, json={"delivery_status": "Received", "actual_quantity": value}).status_code == 400
    payload = {"delivery_status": "Received", "actual_quantity": 93}
    first = client.patch(url, json=payload).get_json()
    assert first["shortage"] == 7 and first["excess"] == 0
    assert [row["stage"] for row in first["delivery_events"]] == ["Dispatched", "In transit", "Received"]
    assert client.patch(url, json=payload).get_json() == first
    assert client.patch(url, json={**payload, "actual_quantity": 101}).status_code == 409
    analytics = client.get("/api/reports/analytics").get_json()
    assert analytics["suppliers"][0]["shortage"] == 7
    assert analytics["suppliers"][0]["measured_receipts"] == 1
    assert analytics["product_trends"] == []


@pytest.mark.parametrize(("mode", "fields", "count"), [
    ("single", {}, 1), ("group", {}, 2), ("group", {"layout": "grid", "rows": "1", "columns": "3"}, 3),
])
def test_media_session_intake(client, received, mode, fields, count):
    outcome = session_upload(client, received, mode, [(png(), "item.png")], **fields)
    assert outcome.status_code == 201, outcome.get_json()
    assert outcome.get_json()["total"] == count


def test_video_timestamps_and_tracking(client, received, tmp_path):
    import cv2
    import numpy as np

    path = tmp_path / "scene.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (128, 96))
    assert writer.isOpened()
    try:
        for index in range(12):
            frame = np.asarray(Image.open(png(index))).copy()
            writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
    with path.open("rb") as stream:
        response = session_upload(client, received, "video", [(stream, path.name)])
    assert response.status_code == 201, response.get_json()
    items = response.get_json()["items"]
    assert {item["timestamp_ms"] for item in items} == {0, 1000, 2000}
    assert len(items) == 6 and len({item["track_id"] for item in items}) == 2


def test_resume_and_review_with_explicit_test_double(client, app, received, monkeypatch):
    class TestEngine:
        def inspect(self, path):
            evidence = Path(app.config["HEATMAP_FOLDER"]) / f"{uuid4().hex}.png"
            Image.open(path).save(evidence)
            return {
                "inspection_id": uuid4().hex,
                "heatmap_image": str(evidence),
                "anomaly_score": 0.5, "threshold": 1.0, "ai_status": "Looks normal",
                "model_version": "patchcore-bottle-v1", "processing_time_ms": 3.0,
            }
    monkeypatch.setattr(inspections, "get_engine", lambda profile: TestEngine())
    reply = session_upload(client, received, "bulk", [(png(), "first.png"), (BytesIO(b"bad"), "bad.png"), (png(), "last.png")])
    session = reply.get_json()
    assert reply.status_code == 201 and session["failed"] == 1
    first = session["items"][0]
    with app.app_context(), compute_slot():
        assert advance(client, session, first).status_code == 409
    processed = advance(client, session, first).get_json()
    assert processed["succeeded"] == 1
    assert advance(client, session, first).get_json()["succeeded"] == 1
    # A new HTTP client can continue a saved run with its server-side queue.
    saved = app.test_client().get(f"/api/inspection-sessions/{session['id']}").get_json()
    finished = advance(client, saved, saved["items"][2]).get_json()
    assert finished["complete"] and finished["succeeded"] == 2
    item = finished["items"][0]["result"]
    assert client.get(item["heatmap_image_url"]).status_code == 200
    url = f"/api/inspections/{item['id']}/decision"
    assert client.patch(url, json={"manual_decision": "Rejected"}).status_code == 400
    assert client.patch(url, json={"manual_decision": "Rejected", "notes": "Fixture review"}).status_code == 200
    report = client.get(f"/api/reports/batch/{received['id']}").get_json()
    assert report["summary"]["rejected"] == 1 and report["sessions"][0]["succeeded"] == 2
    analytics = client.get("/api/reports/analytics").get_json()
    assert analytics["product_trends"][0]["observations"] == 2
    assert b"Session ID" in client.get("/api/reports/inspections.csv").data


def test_backup_validation_and_restore(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    database = root / "instance/qualityvision.db"
    database.parent.mkdir()
    with sqlite3.connect(database) as connection:
        for name in ("batches", "suppliers", "inspections"):
            connection.execute(f"CREATE TABLE {name} (id INTEGER PRIMARY KEY)")
    reference = root / "data/reference/normal.png"
    reference.parent.mkdir(parents=True)
    reference.write_bytes(b"original reference")
    archive = create_backup(root, tmp_path / "snapshot.zip")
    reference.write_bytes(b"updated reference")
    with pytest.raises(ValueError, match="confirmation"):
        restore_backup(root, archive, tmp_path)
    assert reference.read_bytes() == b"updated reference"
    restored = restore_backup(root, archive, tmp_path, confirmed=True)
    assert reference.read_bytes() == b"original reference" and restored.is_file()

    malicious = tmp_path / "unsafe.zip"
    with ZipFile(archive) as original, ZipFile(malicious, "w") as output:
        manifest = json.loads(original.read("manifest.json"))
        manifest["files"]["../escape"] = {"size": 1, "sha256": "x"}
        output.writestr("../escape", "x")
        output.writestr("manifest.json", json.dumps(manifest))
        for name in original.namelist():
            if name != "manifest.json":
                output.writestr(name, original.read(name))
    with pytest.raises(ValueError, match="Unsafe archive"):
        extract_verified(malicious, tmp_path / "extracted")
    assert not (tmp_path / "escape").exists()


def test_legacy_batch_migration(app):
    config = dict(app.config)
    uri = config["SQLALCHEMY_DATABASE_URI"]
    database = Path(uri.removeprefix("sqlite:///"))
    with sqlite3.connect(database) as connection:
        connection.execute("DROP TABLE batches")
        connection.execute("CREATE TABLE batches (id INTEGER PRIMARY KEY, product_name TEXT)")
        connection.execute("INSERT INTO batches (id, product_name) VALUES (4, 'Legacy')")
    create_app(config)
    create_app(config)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT id, product_name, product_id FROM batches").fetchall() == [(4, "Legacy", None)]
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_reference_validation(client, app, tmp_path):
    app.config["RESNET18_WEIGHTS"] = tmp_path / "missing.pth"
    product = client.post("/api/products", json={"sku": "CUSTOM", "name": "Fixture", "category": "custom"}).get_json()
    base = f"/api/products/{product['id']}"
    reply = client.post(base + "/references", data={
        "files": [(png(), "valid.png"), (png(), "duplicate.png"), (BytesIO(b"invalid"), "bad.png")],
    })
    assert reply.get_json()["accepted"] == 1 and len(reply.get_json()["errors"]) == 2
    assert client.post(base + "/training").status_code == 409


def test_real_offline_custom_training_and_inspection(client, app):
    weights = os.environ.get("QV_TEST_WEIGHTS")
    if not weights or not Path(weights).is_file():
        pytest.skip("Set QV_TEST_WEIGHTS to the official cached ResNet-18 weights")
    app.config["RESNET18_WEIGHTS"] = Path(weights)
    product = client.post("/api/products", json={"sku": "LOCAL", "name": "Fixture", "category": "custom"}).get_json()
    base = f"/api/products/{product['id']}"
    for indices in (range(20), range(20, 30)):
        response = client.post(base + "/references", data={"files": [(png(i), f"{i}.png") for i in indices]})
        assert response.get_json()["accepted"] == len(indices)
    started = client.post(base + "/training")
    assert started.status_code == 202, started.get_json()
    latest = None
    for _ in range(160):
        job_status = client.get(base + "/training").get_json()
        latest = job_status["jobs"][0]
        if latest["status"] != "Running" and not job_status["compute_busy"]:
            break
        time.sleep(0.5)
    assert latest["status"] == "Complete", latest
    supplier = create_supplier(client)
    batch = client.post("/api/batches", json={
        "supplier_id": supplier["id"], "product_id": product["id"], "quantity": 10,
        "manufacture_date": date.today().isoformat(),
    }).get_json()
    receive_batch(client, batch["id"])
    run = session_upload(client, batch, "single", [(png(32), "test.png")]).get_json()
    finished = advance(client, run, run["items"][0]).get_json()
    item = finished["items"][0]["result"]
    assert item is not None and item["model_version"] == latest["version"]
    assert client.get(item["heatmap_image_url"]).status_code == 200
    with app.app_context():
        profile = ModelProfile.query.filter_by(product_id=product["id"]).one()
        assert profile.status == "Ready" and profile.evaluation_path is None
        assert db.session.connection().exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []


def test_session_failure_is_persisted_and_next_item_can_advance(client, received, monkeypatch):
    class UnavailableEngine:
        def inspect(self, path):
            raise RuntimeError("test compute failure")

    monkeypatch.setattr(inspections, "get_engine", lambda profile: UnavailableEngine())
    response = session_upload(client, received, "bulk", [(png(), "first.png"), (png(1), "last.png")])
    session = response.get_json()
    assert advance(client, session, session["items"][1]).status_code == 409
    failed = advance(client, session, session["items"][0]).get_json()
    assert failed["failed"] == 1 and not failed["complete"]
    assert failed["items"][0]["error"] and failed["items"][0]["result"] is None
    completed = advance(client, failed, failed["items"][1]).get_json()
    assert completed["failed"] == 2 and completed["complete"]


def test_unreadable_media_rejected(client, received):
    assert session_upload(client, received, "video", [(BytesIO(b"invalid"), "bad.mp4")]).status_code == 400
    assert session_upload(client, received, "group", [(png(), "image.png")], layout="grid", rows="9", columns="2").status_code == 400
    assert client.post("/api/batches/qr/decode", data={"image": (png(), "no-code.png")}).status_code == 422


def test_interrupted_job_is_recovered_in_status(client, app):
    from backend.models import TrainingJob

    with app.app_context():
        db.session.add(TrainingJob(product_id=1, token="interrupted", version="fixture-version"))
        db.session.commit()
    state = client.get("/api/products/1/training").get_json()
    assert state["jobs"][0]["status"] == "Interrupted" and not state["compute_busy"]
