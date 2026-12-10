import json
import math
from pathlib import Path
import re
import shutil

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from sqlalchemy.orm import selectinload
from PIL import Image

from ..extensions import db
from ..general_inspection import (
    TERMINAL, save_png, start_worker, video_metadata, video_schedule, work_folder,
)
from ..media import load_image
from ..models import Batch, GeneralFrame, GeneralObservation, GeneralSession

general_bp = Blueprint("general_sessions", __name__, url_prefix="/api/inspection-sessions/general")
MODES = {"single", "bulk", "group", "video"}
DETECTORS = {"ssdlite", "grounding_dino"}
VIDEOS = {".mp4", ".mov", ".avi", ".webm"}


def url(run_id, filename):
    return f"/api/inspection-sessions/general/{run_id}/evidence/{filename}" if filename else None


def observation_details(item, run_id):
    return {
        "id": item.id, "label": item.label, "region_type": item.region_type, "box": item.box,
        "detector_confidence": item.detector_confidence, "detector_version": item.detector_version,
        "engine_type": item.engine_type, "model_version": item.model_version,
        "checkpoint_version": item.checkpoint_version, "raw_anomaly_score": item.score,
        "calibration_status": item.calibration_status, "threshold": item.threshold,
        "inference_ms": item.elapsed_ms, "triage": item.triage, "error": item.error,
        "crop_url": url(run_id, item.crop), "heatmap_url": url(run_id, item.heatmap),
        "raw_map_url": url(run_id, item.raw_map), "manual_decision": item.manual_decision,
        "notes": item.notes,
    }


def summary(run):
    items = [item for frame in run.frames for item in frame.observations]
    expected = len(video_schedule(run.source_frames, run.source_fps, run.fps)) if run.video else len(run.frames)
    return {
        "id": run.id, "batch_id": run.batch_id, "inspection_mode": "general", "mode": run.mode, "capture_source": run.capture_source,
        "prompt": run.prompt, "detector": run.detector, "status": run.status, "error": run.error,
        "cancel_requested": run.cancel_requested, "created_at": run.created_at.isoformat(),
        "fps": run.fps, "reference_count": len(run.references),
        "source_video_url": url(run.id, run.video),
        "total_frames": expected, "localized_frames": sum(frame.localized for frame in run.frames),
        "annotated_frames": sum(frame.annotated is not None for frame in run.frames),
        "detected": sum(item.region_type == "detected" for item in items),
        "successfully_inspected": sum(item.score is not None for item in items),
        "looks_normal": sum(item.triage == "looks_normal" for item in items),
        "suspected_damage": sum(item.triage == "suspected_damage" for item in items),
        "uncertain": sum(item.triage == "uncertain" for item in items),
        "unsupported": sum(item.triage == "unsupported" for item in items)
                       + sum(bool(frame.error) and not frame.observations for frame in run.frames),
        "pending": sum(item.triage is None for item in items),
        "human_confirmed_defects": sum(item.manual_decision == "Rejected" for item in items),
    }


def details(run):
    return {
        **summary(run),
        "frames": [{
            "id": frame.id, "sequence": frame.sequence, "timestamp_ms": frame.timestamp_ms,
            "original_url": url(run.id, frame.filename), "annotated_url": url(run.id, frame.annotated),
            "source_url": url(run.id, frame.source),
            "error": frame.error,
            "observations": [observation_details(item, run.id) for item in frame.observations],
        } for frame in run.frames],
    }


def create_general(source="upload"):
    mode = request.form.get("mode")
    prompt = request.form.get("object_description", "").strip()
    detector = request.form.get("detector", "ssdlite")
    files = request.files.getlist("files")
    references = request.files.getlist("references")
    if mode not in MODES or not files or len(files) > (20 if mode == "bulk" else 1):
        return jsonify(error="Select a supported mode and its required media"), 400
    if len(prompt) > 160 or len(references) > 4 or detector not in DETECTORS:
        return jsonify(error="Use up to 160 description characters and four normal references"), 400
    batch_id = None
    if request.form.get("batch_id"):
        batch_id = request.form.get("batch_id", type=int)
        batch = db.session.get(Batch, batch_id) if batch_id is not None else None
        if batch is None:
            return jsonify(error="Batch not found"), 404
        if batch.delivery_status != "Received":
            return jsonify(error="An associated batch must be received before inspection"), 409
    layout = None
    if request.form.get("layout"):
        rows = request.form.get("rows", type=int) or 0
        columns = request.form.get("columns", type=int) or 0
        if request.form["layout"] != "grid" or mode not in {"group", "video"} or not 1 <= rows <= 4 or not 1 <= columns <= 4:
            return jsonify(error="Use an explicit grid with one to four rows and columns"), 400
        layout = [rows, columns]
    if references and mode in {"group", "video"} and not prompt:
        return jsonify(error="Describe the object class shared by the references and inspected regions"), 400
    if mode in {"group", "video"} and detector == "grounding_dino" and not prompt and not layout:
        return jsonify(error="Grounding DINO requires an object description"), 400
    fps = None
    if mode == "video":
        try:
            fps = float(request.form.get("fps", "1"))
        except ValueError:
            fps = math.nan
        if not 0.25 <= fps <= 2:
            return jsonify(error="Video sampling rate must be between 0.25 and 2 fps"), 400

    run = GeneralSession(batch_id=batch_id, mode=mode, prompt=prompt, detector=detector, layout=layout, fps=fps, capture_source=source)
    db.session.add(run)
    db.session.flush()
    folder = work_folder(run.id)
    created_folder = False
    try:
        folder.mkdir(parents=True, exist_ok=False)
        created_folder = True
        names = []
        for index, uploaded in enumerate(references):
            name = f"reference-{index}.png"
            save_png(folder / name, load_image(uploaded.stream))
            names.append(name)
        run.references = names
        if mode == "video":
            suffix = Path(files[0].filename or "").suffix.lower()
            if suffix not in VIDEOS:
                raise ValueError("Use MP4, MOV, AVI or WebM")
            run.video = f"source{suffix}"
            files[0].save(folder / run.video)
            run.source_frames, run.source_fps = video_metadata(folder / run.video)
        else:
            for index, uploaded in enumerate(files):
                filename = f"frame-{index}.png"
                try:
                    image = load_image(uploaded.stream)
                except ValueError as error:
                    if mode != "bulk":
                        raise
                    db.session.add(GeneralFrame(
                        session_id=run.id, sequence=index, localized=True, error=str(error),
                    ))
                else:
                    save_png(folder / filename, image)
                    uploaded.stream.seek(0)
                    with Image.open(uploaded.stream) as source_image:
                        suffix = "png" if source_image.format == "PNG" else "jpg"
                    uploaded.stream.seek(0)
                    source = f"input-{index}.{suffix}"
                    uploaded.save(folder / source)
                    db.session.add(GeneralFrame(session_id=run.id, sequence=index, filename=filename, source=source))
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        if created_folder:
            shutil.rmtree(folder)
        if isinstance(error, ValueError):
            return jsonify(error=str(error)), 400
        current_app.logger.exception("Could not stage general session")
        return jsonify(error="Could not save input media"), 500
    start_worker()
    return jsonify(details(run)), 202


@general_bp.get("")
def listing():
    query = GeneralSession.query.options(selectinload(GeneralSession.frames).selectinload(GeneralFrame.observations))
    if request.args.get("batch_id", type=int) is not None:
        query = query.filter_by(batch_id=request.args.get("batch_id", type=int))
    return jsonify([summary(run) for run in query.order_by(GeneralSession.id.desc()).limit(50)])


@general_bp.get("/<int:run_id>")
def get(run_id):
    run = db.session.get(GeneralSession, run_id)
    return jsonify(details(run)) if run else (jsonify(error="General session not found"), 404)


@general_bp.post("/<int:run_id>/<action>")
def control(run_id, action):
    if action not in {"cancel", "resume"}:
        return jsonify(error="Unknown session action"), 404
    run = db.session.get(GeneralSession, run_id)
    if run is None:
        return jsonify(error="General session not found"), 404
    if action == "cancel" and run.status not in TERMINAL:
        run.cancel_requested = True
        if run.status == "queued":
            run.status = "cancelled"
    elif action == "resume":
        if run.status in {"cancelled", "failed"}:
            run.status = "queued"
            run.cancel_requested = False
            run.error = None
        elif run.status == "completed" or run.cancel_requested:
            return jsonify(error="Only a cancelled or failed session can be resumed"), 409
    db.session.commit()
    start_worker()
    return jsonify(details(run))


@general_bp.patch("/<int:run_id>/observations/<int:item_id>")
def review(run_id, item_id):
    item = GeneralObservation.query.join(GeneralFrame).filter(
        GeneralObservation.id == item_id, GeneralFrame.session_id == run_id,
    ).first()
    if item is None:
        return jsonify(error="Observation not found"), 404
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Review payload required"), 400
    decision, notes = payload.get("manual_decision"), payload.get("notes", "")
    if not isinstance(decision, str) or decision not in {"Pending", "Accepted", "Rejected"} or not isinstance(notes, str) or len(notes) > 2000:
        return jsonify(error="Invalid decision or notes"), 400
    if item.triage is None or (decision != "Pending" and not notes.strip()):
        return jsonify(error="Review requires a finished observation and written evidence"), 409
    item.manual_decision = decision
    item.notes = notes.strip() or None
    db.session.commit()
    return jsonify(observation_details(item, run_id))


@general_bp.get("/<int:run_id>/evidence/<filename>")
def evidence(run_id, filename):
    if not re.fullmatch(
        r"(?:(?:frame|annotated|crop|heatmap|map|input)-[0-9]+(?:-[0-9]+)?\.(?:png|jpg|npy)|source\.(?:mp4|mov|avi|webm))",
        filename,
    ):
        return jsonify(error="Evidence not found"), 404
    run = db.session.get(GeneralSession, run_id)
    if run is None:
        return jsonify(error="Evidence not found"), 404
    allowed = {
        asset for frame in run.frames for asset in
        (frame.filename, frame.source, frame.annotated, *(asset for item in frame.observations
                                           for asset in (item.crop, item.heatmap, item.raw_map)))
        if asset
    }
    if filename not in allowed and filename != run.video:
        return jsonify(error="Evidence not found"), 404
    return send_from_directory(work_folder(run_id), filename, as_attachment=filename.endswith(".npy") or filename == run.video)


@general_bp.get("/<int:run_id>/report.json")
def report(run_id):
    run = db.session.get(GeneralSession, run_id)
    if run is None:
        return jsonify(error="General session not found"), 404
    payload = {
        **details(run),
        "disclaimer": (
            "Experimental, uncalibrated observations; no defect probability or unique product count. "
            "Only visible image regions were considered. Human decisions are separate."
        ),
    }
    return current_app.response_class(
        json.dumps(payload, indent=2), mimetype="application/json",
        headers={"Content-Disposition": f'attachment; filename="general-inspection-{run_id}.json"'},
    )
