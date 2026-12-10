from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request

from ..compute import ComputeBusy
from ..extensions import db
from ..media import group_crops, load_image, video_observations
from ..models import Batch, GeneralSession, InspectionSession, SessionItem
from .inspections import inspect_file, serialize
from .products import ready_profile

sessions_bp = Blueprint("sessions", __name__, url_prefix="/api/inspection-sessions")
processing = Lock()
webcam_intake = Lock()
MODES = {"single", "bulk", "group", "video"}


def summary(session):
    done = sum(item.inspection_id is not None for item in session.items)
    failed = sum(item.error is not None for item in session.items)
    return {
        "id": session.id,
        "batch_id": session.batch_id,
        "mode": session.mode,
        "inspection_mode": "specialized",
        "capture_source": session.capture_source,
        "model_version": session.profile.model_version,
        "created_at": session.created_at.isoformat(),
        "total": len(session.items),
        "succeeded": done,
        "failed": failed,
        "complete": done + failed == len(session.items),
    }


def details(session):
    return {
        **summary(session),
        "items": [{
            "id": item.id,
            "label": item.label,
            "timestamp_ms": item.timestamp_ms,
            "track_id": item.track_id,
            "error": item.error,
            "result": serialize(item.inspection) if item.inspection else None,
        } for item in session.items],
    }


def add_item(session, image, label, paths, timestamp=None, track=None):
    filename = f"{uuid4().hex}.png"
    path = Path(current_app.config["UPLOAD_FOLDER"]) / filename
    paths.append(path)
    image.save(path)
    db.session.add(SessionItem(
        session_id=session.id, filename=filename, label=label[:255],
        timestamp_ms=timestamp, track_id=track,
    ))


@sessions_bp.post("")
def create():
    source = request.form.get("capture_source", "upload")
    if source == "webcam":
        if request.form.get("mode") != "single":
            return jsonify(error="A webcam submission must contain one still image"), 400
        with webcam_intake:
            if pending_webcam():
                return jsonify(error="A camera frame is awaiting inspection. Open the pending capture below."), 409
            return create_session(source)
    if source != "upload":
        return jsonify(error="Unsupported capture source"), 400
    return create_session(source)


def pending_webcam():
    general = GeneralSession.query.filter(
        GeneralSession.capture_source == "webcam", GeneralSession.status.in_(("queued", "running")),
    ).order_by(GeneralSession.id).first()
    if general:
        return {"engine": "general", "id": general.id}
    specialized = SessionItem.query.join(InspectionSession).filter(
        InspectionSession.capture_source == "webcam",
        SessionItem.inspection_id.is_(None), SessionItem.error.is_(None),
    ).order_by(SessionItem.id).first()
    return {"engine": "specialized", "id": specialized.session_id} if specialized else None


@sessions_bp.get("/webcam")
def queued_webcam():
    return jsonify(pending_webcam())


def create_session(source):
    inspection_mode = request.form.get("inspection_mode", "specialized")
    if inspection_mode == "general":
        from .general_sessions import create_general
        return create_general(source)
    if inspection_mode != "specialized":
        return jsonify(error="Invalid inspection mode"), 400
    if source == "webcam" and request.form.get("confirm_model_match") != "true":
        return jsonify(error="Confirm the camera subject matches the batch model's trained product and capture conditions"), 409
    mode = request.form.get("mode")
    files = request.files.getlist("files")
    batch = db.session.get(Batch, request.form.get("batch_id", type=int))
    if mode not in MODES or not files or len(files) > (20 if mode == "bulk" else 1):
        return jsonify(error="Select a supported mode and its required media"), 400
    if batch is None:
        return jsonify(error="Batch not found"), 404
    profile = ready_profile(batch.product)
    if batch.delivery_status != "Received" or profile is None:
        return jsonify(error="Use a received batch with a ready product model"), 409

    session = InspectionSession(batch_id=batch.id, profile_id=profile.id, mode=mode, capture_source=source)
    db.session.add(session)
    paths = []
    try:
        db.session.flush()
        if mode in {"single", "bulk"}:
            for index, uploaded in enumerate(files, 1):
                try:
                    image = load_image(uploaded.stream)
                except ValueError as error:
                    db.session.add(SessionItem(
                        session_id=session.id, label=(uploaded.filename or f"Image {index}")[:255],
                        error=str(error),
                    ))
                else:
                    add_item(session, image, uploaded.filename or f"Image {index}", paths)
        elif mode == "group":
            image = load_image(files[0].stream)
            layout = None
            if request.form.get("layout") == "grid":
                rows = request.form.get("rows", type=int) or 0
                columns = request.form.get("columns", type=int) or 0
                if not 1 <= rows <= 4 or not 1 <= columns <= 4:
                    raise ValueError("Grid rows and columns must be between 1 and 4")
                layout = (rows, columns)
            for index, crop in enumerate(group_crops(image, layout), 1):
                add_item(session, crop, f"Region {index}", paths)
        else:
            suffix = Path(files[0].filename or "").suffix.lower()
            if suffix not in {".mp4", ".mov", ".avi", ".webm"}:
                raise ValueError("Use MP4, MOV, AVI or WebM")
            with TemporaryDirectory(prefix="qv-video-") as temp:
                video = Path(temp) / f"recording{suffix}"
                files[0].save(video)
                for image, timestamp, track in video_observations(video):
                    add_item(session, image, f"Track {track} at {timestamp / 1000:.2f}s", paths, timestamp, track)
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        for path in paths:
            path.unlink(missing_ok=True)
        if isinstance(error, ValueError):
            return jsonify(error=str(error)), 400
        current_app.logger.exception("Session intake failed")
        return jsonify(error="Could not prepare the inspection session"), 500
    return jsonify(details(session)), 201


@sessions_bp.get("")
def listing():
    query = InspectionSession.query
    batch_id = request.args.get("batch_id", type=int)
    if batch_id is not None:
        query = query.filter_by(batch_id=batch_id)
    return jsonify([summary(row) for row in query.order_by(InspectionSession.id.desc()).limit(100)])


@sessions_bp.get("/<int:session_id>")
def get(session_id):
    session = db.session.get(InspectionSession, session_id)
    return jsonify(details(session)) if session else (jsonify(error="Session not found"), 404)


@sessions_bp.post("/<int:session_id>/advance")
def advance(session_id):
    # The local application runs with one server process. Commit the result and
    # queue position together so a restart leaves an uncommitted item resumable.
    if not processing.acquire(blocking=False):
        return jsonify(error="Another session item is processing. Retry shortly."), 409
    try:
        session = db.session.get(InspectionSession, session_id)
        if session is None:
            return jsonify(error="Session not found"), 404
        pending = next((item for item in session.items if item.inspection_id is None and item.error is None), None)
        expected = request.get_json(silent=True)
        if not isinstance(expected, dict) or type(expected.get("item_id")) is not int:
            return jsonify(error="An integer item_id is required"), 400
        selected = next((item for item in session.items if item.id == expected["item_id"]), None)
        if selected is None:
            return jsonify(error="Item is not in this session"), 404
        if pending is None or selected.inspection_id is not None or selected.error is not None:
            return jsonify(details(session))
        if selected.id != pending.id:
            return jsonify(error="Process the preceding item first"), 409
        path = Path(current_app.config["UPLOAD_FOLDER"]) / pending.filename
        heatmap = None
        try:
            result, heatmap = inspect_file(session.batch_id, session.profile, path)
            pending.inspection = result
            db.session.commit()
        except ComputeBusy as error:
            return jsonify(error=str(error)), 409
        except Exception:
            db.session.rollback()
            if heatmap:
                heatmap.unlink(missing_ok=True)
            current_app.logger.exception("Session item failed")
            pending.error = "Inspection failed. Check the model files and backend logs."
            db.session.commit()
        return jsonify(details(session))
    finally:
        processing.release()
