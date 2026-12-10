import json
import math
from pathlib import Path

from flask import current_app

from .extensions import db
from .models import Batch, ModelProfile, Product

BUILTINS = (
    ("QV-BTL-001", "Bottle", "bottle"),
    ("QV-SCR-001", "Screw", "screw"),
    ("QV-TIL-001", "Tile", "tile"),
)


def model_paths(profile):
    """Allow only configured local model files, including legacy relative paths."""
    root = Path(current_app.config["MODEL_FOLDER"]).resolve()
    paths = [(Path(current_app.root_path).parent / name).resolve()
             for name in (profile.checkpoint_path, profile.calibration_path)]
    if any(not path.is_relative_to(root) or not path.is_file() for path in paths):
        raise ValueError("Model files are missing or outside the model directory")
    if paths[0].stat().st_size == 0:
        raise ValueError("Model checkpoint is empty")
    return paths


def calibration_values(profile):
    _, calibration = model_paths(profile)
    data = json.loads(calibration.read_text())
    if not isinstance(data, dict) or data.get("model_version") != profile.model_version:
        raise ValueError("Calibration version mismatch")
    for key in ("threshold", "pixel_reference"):
        value = data.get(key)
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError(f"Invalid {key}")
    if data["pixel_reference"] <= 0 or data["threshold"] < 0:
        raise ValueError("Invalid calibration range")
    return data


def seed_catalogue():
    model_root = Path(current_app.config["MODEL_FOLDER"])
    evaluation_root = Path(current_app.config["EVALUATION_FOLDER"])
    for sku, name, category in BUILTINS:
        product = Product.query.filter_by(sku=sku).first()
        if product is None:
            product = Product(sku=sku, name=name, category=category)
            db.session.add(product)
            db.session.flush()
        if product.model_profiles:
            continue
        folder = model_root if category == "bottle" else model_root / category
        evaluation = evaluation_root if category == "bottle" else evaluation_root / category
        db.session.add(ModelProfile(
            product_id=product.id, model_version=f"patchcore-{category}-v1",
            checkpoint_path=str(folder / f"patchcore_{category}_v1.pt"),
            calibration_path=str(folder / "threshold.json"),
            evaluation_path=str(evaluation / "metrics.json"), status="Ready",
        ))
    bottle = Product.query.filter_by(sku="QV-BTL-001", status="Active").first()
    if bottle is not None:
        from sqlalchemy import func
        Batch.query.filter(
            Batch.product_id.is_(None),
            func.lower(func.trim(Batch.product_name)).in_(
                ["bottle", "water bottle", "water bottle 500ml", "plastic water bottle"],
            ),
        ).update({"product_id": bottle.id}, synchronize_session=False)
    db.session.commit()
