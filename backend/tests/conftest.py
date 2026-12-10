import pytest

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
    })


    from backend.models import Product, ModelProfile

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
            checkpoint_path="artifacts/models/patchcore_bottle_v1.pt",
            calibration_path="artifacts/models/threshold.json",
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
