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

    yield app

    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
