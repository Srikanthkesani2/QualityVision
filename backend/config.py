
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Config:

    SQLALCHEMY_DATABASE_URI = (
        f"sqlite:///{ROOT / 'instance' / 'qualityvision.db'}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    UPLOAD_FOLDER = ROOT / "storage" / "uploads"

    HEATMAP_FOLDER = ROOT / "storage" / "heatmaps"

    MODEL_FOLDER = ROOT / "artifacts" / "models"

    EVALUATION_FOLDER = ROOT / "artifacts" / "evaluation"

    ALLOWED_EXTENSIONS = {
        "png",
        "jpg",
        "jpeg",
    }

    JSON_SORT_KEYS = False
