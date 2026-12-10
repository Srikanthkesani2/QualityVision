from datetime import date
from pathlib import Path
import io
import shutil
import pytest

from PIL import Image


def create_supplier(client):
    response = client.post(
        "/api/suppliers",
        json={"name": "Test Supplier"},
    )
    assert response.status_code == 201
    return response.get_json()


def create_batch(client, supplier_id):
    response = client.post(
        "/api/batches",
        json={
            "supplier_id": supplier_id,
            "product_name": "Water Bottle",
            "quantity": 100,
            "manufacture_date": date.today().isoformat(),
        },
    )
    assert response.status_code == 201
    return response.get_json()


def receive_batch(client, batch_id):
    for status in ["In transit", "Received"]:
        response = client.patch(
            f"/api/batches/{batch_id}/status",
            json={"delivery_status": status, **({"actual_quantity": 100} if status == "Received" else {})},
        )
        assert response.status_code == 200


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["database"] == "connected"


def test_supplier_creation(client):
    supplier = create_supplier(client)
    assert supplier["status"] == "Active"
    assert supplier["batch_count"] == 0


def test_invalid_supplier(client):
    response = client.post(
        "/api/suppliers",
        json={"name": ""},
    )
    assert response.status_code == 400


def test_supplier_status_filter(client):
    create_supplier(client)

    for status in ["Active", "active", "All"]:
        response = client.get(
            "/api/suppliers",
            query_string={"status": status},
        )
        assert response.status_code == 200
        assert len(response.get_json()) == 1


def test_batch_creation(client):
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])

    assert batch["quantity"] == 100
    assert batch["delivery_status"] == "Dispatched"
    assert batch["can_inspect"] is False

    response = client.get(
        f"/api/suppliers/{supplier['id']}"
    )
    assert response.get_json()["batch_count"] == 1


def test_invalid_quantity(client):
    supplier = create_supplier(client)

    response = client.post(
        "/api/batches",
        json={
            "supplier_id": supplier["id"],
            "product_name": "Water Bottle",
            "quantity": -10,
            "manufacture_date": date.today().isoformat(),
        },
    )
    assert response.status_code == 400


def test_delivery_transitions(client):
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])
    batch_id = batch["id"]

    response = client.patch(
        f"/api/batches/{batch_id}/status",
        json={"delivery_status": "Received"},
    )
    assert response.status_code == 409

    receive_batch(client, batch_id)

    result = client.get(
        f"/api/batches/{batch_id}"
    ).get_json()

    assert result["delivery_status"] == "Received"
    assert result["can_inspect"] is True
    assert result["received_at"] is not None


def test_inspection_before_receipt(client):
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])

    response = client.post(
        "/api/inspections",
        data={"batch_id": str(batch["id"])},
    )
    assert response.status_code == 409


def test_corrupted_image(client):
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])
    receive_batch(client, batch["id"])

    response = client.post(
        "/api/inspections",
        data={
            "batch_id": str(batch["id"]),
            "image": (io.BytesIO(b"invalid"), "bad.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 400


def test_real_ai_inspection_workflow(client, app):
    supplier = create_supplier(client)
    batch = create_batch(client, supplier["id"])
    receive_batch(client, batch["id"])

    root = Path(__file__).resolve().parents[2]
    folder = root / "data/dataset/bottle/test/broken_large"
    samples = sorted(folder.glob("*.png"))

    source = root / "artifacts/models"
    checkpoint = source / "patchcore_bottle_v1.pt"
    calibration = source / "threshold.json"
    if not samples or not checkpoint.is_file() or not calibration.is_file():
        pytest.skip("Requires the real Bottle dataset, checkpoint and calibration")
    target = Path(app.config["MODEL_FOLDER"])
    shutil.copy2(checkpoint, target / "test-placeholder.pt")
    shutil.copy2(calibration, target / "threshold.json")

    with samples[0].open("rb") as image:
        response = client.post(
            "/api/inspections",
            data={
                "batch_id": str(batch["id"]),
                "image": (image, samples[0].name),
            },
            content_type="multipart/form-data",
        )

    assert response.status_code == 201, response.get_json()

    result = response.get_json()
    inspection_id = result["id"]

    assert result["ai_status"] == "Needs review"
    assert result["anomaly_score"] > result["threshold"]
    assert result["manual_decision"] == "Pending"

    assert len(list(
        Path(app.config["UPLOAD_FOLDER"]).glob("*.png")
    )) == 1

    assert len(list(
        Path(app.config["HEATMAP_FOLDER"]).glob("*.png")
    )) == 1

    for field in ["original_image_url", "heatmap_image_url"]:
        response = client.get(result[field])
        assert response.status_code == 200

        with Image.open(io.BytesIO(response.data)) as image:
            image.verify()

    response = client.patch(
        f"/api/inspections/{inspection_id}/decision",
        json={"manual_decision": "Rejected"},
    )
    assert response.status_code == 400

    response = client.patch(
        f"/api/inspections/{inspection_id}/decision",
        json={
            "manual_decision": "Rejected",
            "notes": "Visible bottle damage",
        },
    )
    assert response.status_code == 200

    report = client.get(
        f"/api/reports/batch/{batch['id']}"
    ).get_json()

    assert report["summary"]["total_inspections"] == 1
    assert report["summary"]["rejected"] == 1

    dashboard = client.get("/api/dashboard").get_json()

    assert dashboard["total_suppliers"] == 1
    assert dashboard["total_batches"] == 1
    assert dashboard["total_inspections"] == 1
    assert dashboard["anomaly_rate"] == 100
    assert dashboard["acceptance_rate"] == 0

    response = client.get("/api/reports/inspections.csv")
    assert response.status_code == 200
    assert result["inspection_code"] in response.get_data(
        as_text=True
    )
