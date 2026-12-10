from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import subprocess
import sys
from threading import Thread
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request

from ..compute import ComputeBusy, compute_slot
from ..extensions import db
from ..media import load_image
from ..models import ModelProfile, Product, TrainingJob

training_bp = Blueprint("training", __name__, url_prefix="/api/products")


def references(product_id):
    return Path(current_app.config["REFERENCE_FOLDER"]) / str(product_id) / "images"


def workdir(job):
    return Path(current_app.config["REFERENCE_FOLDER"]) / str(job.product_id) / job.token


@training_bp.get("/<int:product_id>/training")
def status(product_id):
    if db.session.get(Product, product_id) is None:
        return jsonify(error="Product not found"), 404
    busy = False
    try:
        with compute_slot():
            TrainingJob.query.filter_by(status="Running").update({"status": "Interrupted"})
            db.session.commit()
    except ComputeBusy:
        busy = True
    jobs = TrainingJob.query.filter_by(product_id=product_id).order_by(TrainingJob.id.desc()).limit(20)
    models = ModelProfile.query.filter_by(product_id=product_id).order_by(ModelProfile.id.desc()).all()
    data = []
    for job in jobs:
        log = workdir(job) / "training.log"
        tail = ""
        if log.is_file():
            with log.open("rb") as handle:
                handle.seek(max(0, log.stat().st_size - 8192))
                tail = handle.read(8192).decode(errors="replace")
        data.append({"id": job.id, "status": job.status, "version": job.version, "log": tail})
    return jsonify(
        reference_count=len(list(references(product_id).glob("*.png"))),
        compute_busy=busy,
        weights_available=Path(current_app.config["RESNET18_WEIGHTS"]).is_file(),
        jobs=data,
        models=[{"id": model.id, "version": model.model_version, "status": model.status} for model in models],
    )


@training_bp.post("/<int:product_id>/references")
def upload(product_id):
    if db.session.get(Product, product_id) is None:
        return jsonify(error="Product not found"), 404
    files = request.files.getlist("files")
    if not 1 <= len(files) <= 20:
        return jsonify(error="Upload between 1 and 20 normal PNG or JPEG images"), 400
    try:
        with compute_slot():
            target = references(product_id)
            target.mkdir(parents=True, exist_ok=True)
            known = {path.stem for path in target.glob("*.png")}
            accepted = 0
            errors = []
            for upload in files:
                try:
                    image = load_image(upload.stream)
                    if min(image.size) < 64:
                        raise ValueError("Reference image must be at least 64×64")
                    buffer = BytesIO()
                    image.save(buffer, format="PNG")
                    payload = buffer.getvalue()
                    digest = sha256(payload).hexdigest()
                    if digest in known:
                        raise ValueError("Duplicate image")
                    if len(known) >= 80:
                        raise ValueError("Reference dataset already contains 80 images")
                    with (target / f"{digest}.png").open("xb") as handle:
                        handle.write(payload)
                    known.add(digest)
                    accepted += 1
                except ValueError as error:
                    errors.append({"file": upload.filename, "error": str(error)})
            return jsonify(accepted=accepted, errors=errors, reference_count=len(known))
    except ComputeBusy as error:
        return jsonify(error=str(error)), 409


@training_bp.post("/<int:product_id>/training")
def start(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error="Product not found"), 404
    if product.status != "Active":
        return jsonify(error="Activate the product before training"), 409
    weights = Path(current_app.config["RESNET18_WEIGHTS"]).resolve()
    if not weights.is_file():
        return jsonify(error="Install the official ResNet-18 weights in the local cache before training"), 409
    try:
        with compute_slot() as slot:
            images = sorted(references(product_id).glob("*.png"))
            if len(images) < 30:
                return jsonify(error="At least 30 distinct normal reference images are required"), 400
            TrainingJob.query.filter_by(status="Running").update({"status": "Interrupted"})
            token = uuid4().hex
            job = TrainingJob(product_id=product.id, token=token, version=f"patchcore-product-{product.id}-{token[:12]}")
            db.session.add(job)
            db.session.flush()
            directory = workdir(job)
            directory.mkdir(parents=True)
            manifest = directory / "job.json"
            config = {key: str(current_app.config[key]) for key in (
                "SQLALCHEMY_DATABASE_URI", "REFERENCE_FOLDER", "MODEL_FOLDER", "UPLOAD_FOLDER", "HEATMAP_FOLDER", "EVALUATION_FOLDER",
            )}
            manifest.write_text(json.dumps({
                "id": job.id, "config": config, "images": [str(path) for path in images], "weights": str(weights),
            }))
            db.session.commit()
            try:
                with (directory / "training.log").open("ab") as log:
                    environment = {**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONUNBUFFERED": "1"}
                    process = subprocess.Popen(
                        [sys.executable, "-m", "backend.ai.train_custom", str(manifest), str(slot.fileno())],
                        cwd=Path(current_app.root_path).parent,
                        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                        start_new_session=True, pass_fds=(slot.fileno(),), env=environment,
                    )
                    Thread(target=process.wait, daemon=True).start()
            except OSError:
                job.status = "Failed"
                db.session.commit()
                current_app.logger.exception("Could not start training")
                return jsonify(error="Could not start the local training worker"), 500
            return jsonify(id=job.id, version=job.version, status=job.status), 202
    except ComputeBusy as error:
        return jsonify(error=str(error)), 409


@training_bp.post("/<int:product_id>/models/<int:model_id>/activate")
def activate(product_id, model_id):
    from ..model_registry import calibration_values
    from .inspections import get_engine

    profile = db.session.get(ModelProfile, model_id)
    if profile is None or profile.product_id != product_id:
        return jsonify(error="Model version not found"), 404
    try:
        with compute_slot():
            calibration_values(profile)
            get_engine(profile)
            ModelProfile.query.filter(
                ModelProfile.product_id == product_id, ModelProfile.id != model_id,
                ModelProfile.status == "Ready",
            ).update({"status": "Retired"})
            profile.status = "Ready"
            db.session.commit()
    except ComputeBusy as error:
        return jsonify(error=str(error)), 409
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Model readiness validation failed")
        return jsonify(error="Model checkpoint or calibration failed validation"), 422
    return jsonify(version=profile.model_version)
