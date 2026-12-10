
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Config:

    SQLALCHEMY_DATABASE_URI = (
        f"sqlite:///{ROOT / 'instance' / 'qualityvision.db'}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    REFERENCE_FOLDER = ROOT / "data" / "reference"
    RESNET18_WEIGHTS = Path(os.environ.get(
        "QV_RESNET18_WEIGHTS", Path(os.environ.get("TORCH_HOME", Path.home() / ".cache" / "torch"))
        / "hub" / "checkpoints" / "resnet18-f37072fd.pth",
    ))

    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    UPLOAD_FOLDER = ROOT / "storage" / "uploads"

    HEATMAP_FOLDER = ROOT / "storage" / "heatmaps"

    GENERAL_MODEL_FOLDER = Path(os.environ.get("QV_GENERAL_MODELS", ROOT / "artifacts" / "models" / "general"))

    MODEL_FOLDER = ROOT / "artifacts" / "models"

    EVALUATION_FOLDER = ROOT / "artifacts" / "evaluation"

    ALLOWED_EXTENSIONS = {
        "png",
        "jpg",
        "jpeg",
    }

    JSON_SORT_KEYS = False
