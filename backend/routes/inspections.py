
import uuid
import warnings

from pathlib import Path
from threading import Lock

from PIL import Image, ImageOps, UnidentifiedImageError

from flask import (
    Blueprint,
    jsonify,
    request,
    current_app,
    send_from_directory,
)

from ..extensions import db
from ..models import Batch, Inspection, utc_now


inspections_bp = Blueprint(
    "inspections",
    __name__,
    url_prefix="/api/inspections",
)

from .products import ready_profile

ROOT = Path(__file__).resolve().parents[2]

engine = None
engine_key = None
engine_lock = Lock()


def get_engine(profile):

    global engine, engine_key

    checkpoint = ROOT / profile.checkpoint_path
    calibration = ROOT / profile.calibration_path

    key = (
        profile.model_version,
        str(checkpoint),
        checkpoint.stat().st_mtime_ns,
        str(calibration),
        calibration.stat().st_mtime_ns,
        str(current_app.config["HEATMAP_FOLDER"]),
    )

    if engine is None or engine_key != key:

        from ..ai.inspection import InspectionEngine

        engine = None
        engine_key = None

        candidate = InspectionEngine(
            heatmap_dir=current_app.config["HEATMAP_FOLDER"],
            model_path=checkpoint,
            calibration_path=calibration,
        )

        if candidate.ai.model_version != profile.model_version:
            raise RuntimeError("Model registry version mismatch")

        engine = candidate
        engine_key = key

    return engine


def serialize(item):

    return {
        "id": item.id,
        "inspection_code": item.inspection_code,
        "batch_id": item.batch_id,
        "batch_code": item.batch.batch_code,
        "product_name": item.batch.product_name,
        "supplier_name": item.batch.supplier.name,
        "anomaly_score": item.anomaly_score,
        "threshold": item.threshold,
        "ai_status": item.ai_status,
        "model_version": item.model_version,
        "processing_time_ms": item.processing_time_ms,
        "manual_decision": item.manual_decision,
        "notes": item.notes,
        "original_image_url": (
            f"/api/inspections/{item.id}/image/original"
        ),
        "heatmap_image_url": (
            f"/api/inspections/{item.id}/image/heatmap"
        ),
        "created_at": item.created_at.isoformat(),
        "reviewed_at": (
            item.reviewed_at.isoformat()
            if item.reviewed_at else None
        ),
    }


@inspections_bp.post("")
def create_inspection():

    batch_id = request.form.get(
        "batch_id", type=int
    )

    if not batch_id:

        return jsonify({
            "error": "Batch ID is required"
        }), 400

    batch = db.session.get(Batch, batch_id)

    if batch is None:

        return jsonify({
            "error": "Batch not found"
        }), 404

    if batch.delivery_status != "Received":

        return jsonify({
            "error": (
                "Batch must be received before inspection"
            )
        }), 409

    profile = ready_profile(batch.product)

    if profile is None:
        return jsonify({
            "error": (
                "No ready AI model for this batch product"
            )
        }), 409

    uploaded = request.files.get("image")

    if uploaded is None or not uploaded.filename:

        return jsonify({
            "error": "Product image is required"
        }), 400

    extension = Path(
        uploaded.filename
    ).suffix.lower().lstrip(".")

    if extension not in {"png", "jpg", "jpeg"}:

        return jsonify({
            "error": "Only PNG and JPEG images are supported"
        }), 400

    upload_dir = Path(
        current_app.config["UPLOAD_FOLDER"]
    )

    upload_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_name = f"{uuid.uuid4().hex}.png"

    image_path = upload_dir / file_name

    heatmap_path = None

    try:

        with warnings.catch_warnings():

            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning,
            )

            with Image.open(uploaded.stream) as image:

                if image.format not in {"PNG", "JPEG"}:

                    return jsonify({
                        "error": "Invalid image format"
                    }), 400

                if image.width * image.height > 20000000:

                    return jsonify({
                        "error": "Image resolution is too large"
                    }), 400

                image = ImageOps.exif_transpose(image)

                image = image.convert("RGB")

                image.thumbnail((2048, 2048))

                image.save(
                    image_path,
                    format="PNG",
                )

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
    ):

        image_path.unlink(missing_ok=True)

        return jsonify({
            "error": "Invalid or corrupted image"
        }), 400

    try:

        with engine_lock:

            result = get_engine(profile).inspect(image_path)

        heatmap_path = Path(
            result["heatmap_image"]
        )

        item = Inspection(
            inspection_code=(
                "INS-" + result["inspection_id"].upper()
            ),
            batch_id=batch.id,
            original_image=image_path.name,
            heatmap_image=heatmap_path.name,
            anomaly_score=result["anomaly_score"],
            threshold=result["threshold"],
            ai_status=result["ai_status"],
            model_version=result["model_version"],
            processing_time_ms=result["processing_time_ms"],
            manual_decision="Pending",
        )

        db.session.add(item)

        db.session.commit()

    except Exception:

        db.session.rollback()

        image_path.unlink(missing_ok=True)

        if heatmap_path is not None:

            heatmap_path.unlink(missing_ok=True)

        current_app.logger.exception(
            "Inspection failed"
        )

        return jsonify({
            "error": (
                "AI inspection failed. Check backend logs."
            )
        }), 500

    return jsonify(serialize(item)), 201


@inspections_bp.get("")
def list_inspections():

    query = Inspection.query

    batch_id = request.args.get(
        "batch_id", type=int
    )

    ai_status = request.args.get("ai_status")

    decision = request.args.get(
        "manual_decision"
    )

    if batch_id is not None:

        query = query.filter_by(
            batch_id=batch_id
        )

    if ai_status:

        query = query.filter_by(
            ai_status=ai_status
        )

    if decision:

        query = query.filter_by(
            manual_decision=decision
        )

    items = query.order_by(
        Inspection.created_at.desc()
    ).all()

    return jsonify([
        serialize(item) for item in items
    ])


@inspections_bp.get("/<int:inspection_id>")
def get_inspection(inspection_id):

    item = db.session.get(
        Inspection,
        inspection_id,
    )

    if item is None:

        return jsonify({
            "error": "Inspection not found"
        }), 404

    return jsonify(serialize(item))


@inspections_bp.patch(
    "/<int:inspection_id>/decision"
)
def update_decision(inspection_id):

    item = db.session.get(
        Inspection,
        inspection_id,
    )

    if item is None:

        return jsonify({
            "error": "Inspection not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "error": "Invalid JSON object"
        }), 400

    decision = data.get("manual_decision")

    if (
        not isinstance(decision, str)
        or decision not in (
            "Accepted",
            "Rejected",
            "Pending",
        )
    ):

        return jsonify({
            "error": "Invalid manual decision"
        }), 400

    notes = data.get("notes", "")

    if (
        not isinstance(notes, str)
        or len(notes) > 2000
    ):

        return jsonify({
            "error": "Invalid inspection notes"
        }), 400

    if (
        decision == "Rejected"
        or (
            decision == "Accepted"
            and item.ai_status == "Needs review"
        )
    ) and not notes.strip():

        return jsonify({
            "error": "Review notes are required"
        }), 400

    item.manual_decision = decision

    item.notes = notes.strip()

    item.reviewed_at = (
        utc_now()
        if decision != "Pending"
        else None
    )

    db.session.commit()

    return jsonify(serialize(item))


@inspections_bp.get(
    "/<int:inspection_id>/image/<kind>"
)
def get_image(inspection_id, kind):

    item = db.session.get(
        Inspection,
        inspection_id,
    )

    if item is None:

        return jsonify({
            "error": "Inspection not found"
        }), 404

    if kind == "original":

        directory = current_app.config[
            "UPLOAD_FOLDER"
        ]

        filename = item.original_image

    elif kind == "heatmap":

        directory = current_app.config[
            "HEATMAP_FOLDER"
        ]

        filename = item.heatmap_image

    else:

        return jsonify({
            "error": "Invalid image type"
        }), 404

    return send_from_directory(
        directory,
        filename,
    )
