import sqlite3
from pathlib import Path

from backend.app import create_app
from backend.extensions import db
from backend.models import GeneralFrame, GeneralObservation, GeneralSession
from .test_sprint import png
from .test_workflow import create_batch, create_supplier, receive_batch


def prepare_reviews(client, app):
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])
    receive_batch(client, batch["id"])
    with app.app_context():
        session = GeneralSession(batch_id=batch["id"], mode="video", detector="ssdlite", status="completed")
        db.session.add(session)
        db.session.flush()
        frame = GeneralFrame(session_id=session.id, sequence=0, timestamp_ms=1100, localized=True)
        db.session.add(frame)
        db.session.flush()
        items = [GeneralObservation(
            frame_id=frame.id, label=f"Region {i}", region_type="manual_grid",
            triage="uncertain", score=0.37, manual_decision=decision, notes="Reviewer evidence",
        ) for i, decision in enumerate(("Rejected", "Accepted", "Pending"))]
        db.session.add_all(items)
        db.session.commit()
        ids = [item.id for item in items]
    return batch, ids


def test_policy_counts_distinct_reviewed_units_and_keeps_denominators_nullable(client, app):
    batch, ids = prepare_reviews(client, app)
    base = f"/api/quality/batches/{batch['id']}"
    result = client.get(base).json
    assert result["coverage"] is None and result["uninspected_units"] is None
    assert result["counts"]["observations"] == 3 and result["counts"]["human_confirmed_defects"] == 1
    for item in ids[:2]:
        response = client.put(base + "/unit-evidence", json={
            "engine": "general", "observation_id": item, "unit_code": "UNIT-0001",
        })
        assert response.status_code == 200, response.json
    assert client.put(base + "/unit-evidence", json={
        "engine": "general", "observation_id": ids[2], "unit_code": "UNIT-0002",
    }).status_code == 409
    result = client.get(base).json
    assert result["verified_units"] == result["confirmed_defective_units"] == 1
    assert result["coverage"] == 0.01 and result["observed_unit_defect_rate"] == 1
    assert result["recommendation"] == "Hold for review"
    assert result["counts"]["ai_flagged"] == 0 and result["counts"]["uncertain"] == 3
    assert result["uninspected_units"] is None
    supplier = client.get("/api/quality/suppliers").json["groups"][0]
    assert supplier["verified_units"] == 1 and supplier["reviewed_observations"] == 2


def test_ncr_snapshots_only_confirmed_findings_and_exports(client, app):
    batch, ids = prepare_reviews(client, app)
    url = f"/api/quality/batches/{batch['id']}/incidents"
    assert client.post(url, json={"observations": [{"engine": "general", "id": ids[1]}]}).status_code == 409
    response = client.post(url, json={"observations": [{"engine": "general", "id": ids[0]}]})
    assert response.status_code == 201, response.json
    incident = response.json
    assert len(incident["findings"]) == 1 and incident["findings"][0]["timestamp_ms"] == 1100
    assert incident["findings"][0]["notes"] == "Reviewer evidence"
    assert incident["verified_units"] is None
    for ext, content in (("pdf", b"%PDF-"), ("csv", b"Reviewer evidence")):
        export = client.get(f"/api/quality/incidents/{incident['id']}.{ext}")
        assert export.status_code == 200 and content in export.data
        assert "attachment" in export.headers["Content-Disposition"]


def test_webcam_ingestion_is_bounded_and_specialized_requires_confirmation(client, app):
    batch = create_batch(client, create_supplier(client)["id"])
    receive_batch(client, batch["id"])
    def capture(engine, **extra):
        return client.post("/api/inspection-sessions", data={
            "inspection_mode": engine, "mode": "single", "capture_source": "webcam",
            "batch_id": str(batch["id"]), "files": [(png(), "webcam.png")], **extra,
        })
    assert capture("specialized").status_code == 409
    assert capture("general").status_code == 202
    assert capture("general").status_code == 409


def test_camera_migration_preserves_v21_rows(app):
    path = Path(app.config["SQLALCHEMY_DATABASE_URI"].removeprefix("sqlite:///"))
    with app.app_context():
        db.session.add(GeneralSession(id=100, mode="single", detector="ssdlite", status="completed"))
        db.session.commit()
    with sqlite3.connect(path) as connection:
        connection.execute("ALTER TABLE general_sessions DROP COLUMN capture_source")
    upgraded = create_app(dict(app.config))
    with upgraded.app_context():
        assert db.session.get(GeneralSession, 100).capture_source == "upload"


def test_category_policy_is_versioned_and_assessment_stays_advisory(client, app):
    batch, ids = prepare_reviews(client, app)
    base = f"/api/quality/batches/{batch['id']}"
    snapshot = client.get(base).json
    policy = snapshot["policy"]
    params = {
        "category": policy["category"], "base_version": policy["version"],
        "limits": {"min_coverage": 0.01, "max_defect_rate": 0.5,
                   "discrepancy_tolerance": 0, "hold_confirmed_observations": 2},
    }
    result = client.post("/api/quality/policies", json=params)
    assert result.status_code == 201 and result.json["version"] == 1
    assert client.post("/api/quality/policies", json=params).status_code == 409
    for id_, code in zip(ids[:2], ("UNIT-1", "UNIT-2")):
        assert client.put(base + "/unit-evidence", json={
            "engine": "general", "observation_id": id_, "unit_code": code,
        }).status_code == 200
    assessment = client.get(base).json
    assert assessment["coverage"] == 0.02 and assessment["observed_unit_defect_rate"] == 0.5
    assert assessment["recommendation"] == "Needs further inspection"  # One pending observation.
    with app.app_context():
        item = db.session.get(GeneralObservation, ids[2])
        item.manual_decision = "Accepted"
        db.session.commit()
    assessment = client.get(base).json
    assert assessment["recommendation"] == "Eligible for human acceptance review"
    assert assessment["uninspected_units"] is None
    supplier = client.get("/api/quality/suppliers").json["groups"][0]
    assert supplier["trend"][0]["verified_units"] == 2


def test_incident_remains_a_snapshot_and_csv_escapes_formula(client, app):
    batch, ids = prepare_reviews(client, app)
    with app.app_context():
        item = db.session.get(GeneralObservation, ids[0])
        item.notes = "=1+1"
        db.session.commit()
    report = client.post(f"/api/quality/batches/{batch['id']}/incidents", json={
        "observations": [{"engine": "general", "id": ids[0]}],
    }).json
    with app.app_context():
        item = db.session.get(GeneralObservation, ids[0])
        item.notes = "Updated opinion"
        item.manual_decision = "Accepted"
        db.session.commit()
    export = client.get(f"/api/quality/incidents/{report['id']}.csv")
    assert b"'=1+1" in export.data and b"Updated opinion" not in export.data
