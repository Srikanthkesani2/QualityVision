import json

from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    current_app,
    request,
    send_from_directory,
)

from ..config import ROOT


system_bp = Blueprint(
    "system",
    __name__,
    url_prefix="/api/system",
)


DATASET_ROOT = ROOT / "data" / "dataset"

PRODUCT_CATEGORIES = {
    "bottle": {
        "good": "Normal bottle",
        "broken_large": "Large damage",
        "broken_small": "Small damage",
        "contamination": "Contamination",
    },
    "screw": {
        "good": "Normal screw",
        "manipulated_front": "Front damage",
        "scratch_head": "Head scratch",
        "scratch_neck": "Neck scratch",
        "thread_side": "Side thread damage",
        "thread_top": "Top thread damage",
    },
    "tile": {
        "good": "Normal tile",
        "crack": "Crack",
        "glue_strip": "Glue strip",
        "gray_stroke": "Gray stroke",
        "oil": "Oil contamination",
        "rough": "Rough surface",
    },
}


@system_bp.get("/model")
def model_information():

    product = request.args.get("product", "bottle")

    if product not in PRODUCT_CATEGORIES:
        return jsonify(error="Unsupported product category"), 400

    model_folder = Path(
        current_app.config["MODEL_FOLDER"]
    )

    evaluation_folder = Path(
        current_app.config["EVALUATION_FOLDER"]
    )

    if product != "bottle":
        model_folder /= product
        evaluation_folder /= product

    model_path = (
        model_folder / f"patchcore_{product}_v1.pt"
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
        "dataset": f"MVTec AD - {product.title()}",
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
            f"Evaluation scope is the MVTec AD {product.title()} category." if metrics else "No evaluation results are available for this model.",
            "Performance on unrelated products is not validated.",
            "Anomaly scores are not confidence percentages.",
            "Human review is required for quality decisions.",
        ],
    })



@system_bp.get("/samples")
def sample_images():

    product = request.args.get("product", "bottle")

    if product not in PRODUCT_CATEGORIES:
        return jsonify(error="Unsupported product category"), 400

    samples = []

    for category, label in PRODUCT_CATEGORIES[product].items():

        folder = DATASET_ROOT / product / "test" / category

        for image in sorted(folder.glob("*.png")):

            samples.append({
                "id": f"{product}-{category}-{image.stem}",
                "product": product,
                "category": category,
                "label": label,
                "filename": image.name,
                "image_url": (
                    f"/api/system/samples/"
                    f"{product}/{category}/{image.name}"
                ),
            })

    return jsonify(samples)


@system_bp.get("/samples/<product>/<category>/<filename>")
def get_product_sample(product, category, filename):

    if category not in PRODUCT_CATEGORIES.get(product, {}):
        return jsonify(error="Invalid sample category"), 404

    folder = DATASET_ROOT / product / "test" / category

    allowed = {
        image.name for image in folder.glob("*.png")
    }

    if filename not in allowed:
        return jsonify(error="Sample image not found"), 404

    return send_from_directory(folder, filename)


@system_bp.get("/samples/<category>/<filename>")
def get_sample(category, filename):

    return get_product_sample("bottle", category, filename)
