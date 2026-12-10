import json
import pytest
from pathlib import Path

from backend.app import create_app
from backend.extensions import db
from backend.routes import inspections


@pytest.fixture()
def app(tmp_path, monkeypatch):
    database = tmp_path / "test.db"

    monkeypatch.setattr(inspections, "engine", None)

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database}",
        "UPLOAD_FOLDER": tmp_path / "uploads",
        "HEATMAP_FOLDER": tmp_path / "heatmaps",
        "MODEL_FOLDER": tmp_path / "models",
        "REFERENCE_FOLDER": tmp_path / "reference",
        "EVALUATION_FOLDER": tmp_path / "evaluation",
    })


    from backend.models import Product, ModelProfile

    model_dir = Path(app.config["MODEL_FOLDER"])
    checkpoint = model_dir / "test-placeholder.pt"
    checkpoint.write_bytes(b"test fixture for artifact availability checks")
    calibration = model_dir / "threshold.json"
    calibration.write_text(json.dumps({
        "model_version": "patchcore-bottle-v1",
        "threshold": 1.0,
        "pixel_reference": 2.0,
    }))

    with app.app_context():

        product = Product(
            sku="QV-BTL-001",
            name="Bottle",
            category="bottle",
            status="Active",
        )

        db.session.add(product)
        db.session.flush()

        db.session.add(ModelProfile(
            product_id=product.id,
            model_version="patchcore-bottle-v1",
            checkpoint_path=str(checkpoint),
            calibration_path=str(calibration),
            evaluation_path="artifacts/evaluation/metrics.json",
            status="Ready",
        ))

        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
