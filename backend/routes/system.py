import json

from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    current_app,
    send_from_directory,
)

from ..config import ROOT


system_bp = Blueprint(
    "system",
    __name__,
    url_prefix="/api/system",
)

SAMPLE_ROOT = (
    ROOT / "data" / "dataset" / "bottle" / "test"
)

CATEGORIES = {
    "good": "Normal bottle",
    "broken_large": "Large damage",
    "broken_small": "Small damage",
    "contamination": "Contamination",
}


@system_bp.get("/model")
def model_information():

    model_folder = Path(
        current_app.config["MODEL_FOLDER"]
    )

    evaluation_folder = Path(
        current_app.config["EVALUATION_FOLDER"]
    )

    model_path = (
        model_folder / "patchcore_bottle_v1.pt"
    )

    calibration_path = (
        model_folder / "threshold.json"
    )

    metrics_path = (
        evaluation_folder / "metrics.json"
    )

    try:

        calibration = (
            json.loads(calibration_path.read_text())
            if calibration_path.is_file()
            else None
        )

        metrics = (
            json.loads(metrics_path.read_text())
            if metrics_path.is_file()
            else None
        )

    except (OSError, ValueError):

        return jsonify({
            "error": "Model metadata could not be read"
        }), 500

    return jsonify({
        "model_name": "PatchCore",
        "model_version": (
            calibration.get("model_version")
            if calibration else None
        ),
        "backbone": "ResNet-18",
        "framework": "PyTorch / Anomalib",
        "dataset": "MVTec AD - Bottle",
        "image_size": [224, 224],
        "device": "CPU",
        "execution": "Local",
        "model_file_exists": model_path.is_file(),
        "calibration_exists": (
            calibration_path.is_file()
        ),
        "evaluation_exists": metrics_path.is_file(),
        "required_files_available": (
            model_path.is_file()
            and calibration is not None
        ),
        "model_size_mb": (
            round(
                model_path.stat().st_size
                / (1024 * 1024),
                2,
            )
            if model_path.is_file() else None
        ),
        "calibration": calibration,
        "evaluation": metrics,
        "limitations": [
            "Trained on the MVTec Bottle category.",
            "Performance on unrelated products is not validated.",
            "Anomaly scores are not confidence percentages.",
            "Human review is required for quality decisions.",
        ],
    })


@system_bp.get("/samples")
def sample_images():

    samples = []

    for category, label in CATEGORIES.items():

        folder = SAMPLE_ROOT / category

        if not folder.is_dir():
            continue

        images = sorted(folder.glob("*.png"))[:5]

        for image in images:

            samples.append({
                "id": f"{category}-{image.stem}",
                "category": category,
                "label": label,
                "filename": image.name,
                "image_url": (
                    f"/api/system/samples/"
                    f"{category}/{image.name}"
                ),
            })

    return jsonify(samples)


@system_bp.get("/samples/<category>/<filename>")
def get_sample(category, filename):

    if category not in CATEGORIES:

        return jsonify({
            "error": "Invalid sample category"
        }), 404

    folder = SAMPLE_ROOT / category

    allowed = {
        image.name
        for image in sorted(folder.glob("*.png"))[:5]
    }

    if filename not in allowed:

        return jsonify({
            "error": "Sample image not found"
        }), 404

    return send_from_directory(
        folder,
        filename,
    )
