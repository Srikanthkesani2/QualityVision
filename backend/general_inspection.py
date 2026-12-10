"""Persistent CPU work for experimental general inspection."""
from pathlib import Path
from threading import Lock, Thread
from time import sleep
from uuid import uuid4

from flask import current_app
from PIL import Image, ImageDraw

from .ai.general import ModelUnavailable, WINCLIP_VERSION, WinClip, blend_evidence, load_detector
from .compute import ComputeBusy, compute_slot
from .extensions import db
from .models import GeneralFrame, GeneralObservation, GeneralSession
from .routes import inspections

MAX_VIDEO_SECONDS = 20
MAX_VIDEO_SAMPLES = 20
MAX_INFERENCES = 60
TERMINAL = {"completed", "cancelled", "failed"}
start_lock = Lock()


def work_folder(run_id):
    return Path(current_app.config["UPLOAD_FOLDER"]) / "general" / str(run_id)


def save_png(path, image):
    temp = path.with_name(f"{uuid4().hex}.tmp")
    try:
        image.save(temp, format="PNG")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def read_png(path):
    with Image.open(path) as image:
        return image.convert("RGB")


def video_metadata(path):
    import cv2
    from math import isfinite

    capture = cv2.VideoCapture(str(path))
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        count = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        width = capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        if not capture.isOpened() or not all(isfinite(value) and value > 0 for value in (fps, count, width, height)):
            raise ValueError("Unable to decode the video metadata")
        if not 1 <= fps <= 120 or count / fps > MAX_VIDEO_SECONDS or width > 1920 or height > 1080:
            raise ValueError("Video must be at most 20 seconds and 1920×1080")
        return int(count), fps
    finally:
        capture.release()


def video_schedule(count, source_fps, rate):
    from math import ceil

    return list(dict.fromkeys(
        min(count - 1, round(index * source_fps / rate))
        for index in range(min(MAX_VIDEO_SAMPLES, ceil(count / source_fps * rate)))
    ))


def cancelled(run):
    db.session.refresh(run, attribute_names=["cancel_requested"])
    if run.cancel_requested:
        run.status = "cancelled"
        db.session.commit()
        return True
    return False


def stage_video(run, folder):
    import cv2

    schedule = video_schedule(run.source_frames, run.source_fps, run.fps)
    staged = {frame.sequence for frame in run.frames}
    capture = cv2.VideoCapture(str(folder / run.video))
    try:
        for sequence, source_index in enumerate(schedule):
            if cancelled(run):
                return False
            if sequence in staged:
                continue
            capture.set(cv2.CAP_PROP_POS_FRAMES, source_index)
            ok, pixels = capture.read()
            filename = f"frame-{sequence}.png" if ok else None
            if ok:
                save_png(folder / filename, Image.fromarray(cv2.cvtColor(pixels, cv2.COLOR_BGR2RGB)))
            db.session.add(GeneralFrame(
                session_id=run.id, sequence=sequence, filename=filename,
                timestamp_ms=round(source_index / run.source_fps * 1000),
                localized=not ok, error=None if ok else "Unable to decode this sampled frame",
            ))
            db.session.commit()
    finally:
        capture.release()
    return True


def grid_regions(image, layout):
    rows, columns = layout
    for row in range(rows):
        for column in range(columns):
            yield (
                column * image.width // columns, row * image.height // rows,
                (column + 1) * image.width // columns, (row + 1) * image.height // rows,
            )


def stage_regions(run, folder, directory):
    todo = [frame for frame in run.frames if not frame.localized]
    if not todo:
        return True
    detection = run.mode in {"group", "video"} and not run.layout
    detector = None
    detector_error = None
    if detection:
        try:
            detector = load_detector(run.detector, directory)
        except ModelUnavailable as error:
            detector_error = str(error)
    for frame in todo:
        if cancelled(run):
            return False
        image = read_png(folder / frame.filename)
        if detector is not None:
            try:
                regions = [
                    (region.box, region.label, "detected", region.confidence, region.version)
                    for region in detector.detect(image, run.prompt)
                ]
            except ModelUnavailable as error:
                frame.error = str(error)
                regions = []
            if not regions and not frame.error:
                frame.error = "No supported object detected in this image"
        elif detection:
            frame.error = detector_error
            regions = []
        elif run.layout:
            regions = [(box, run.prompt or "Manual grid slot", "manual_grid", None, None)
                       for box in grid_regions(image, run.layout) if box[2] > box[0] and box[3] > box[1]]
        else:
            regions = [((0, 0, image.width, image.height), run.prompt or "Whole image", "whole_image", None, None)]
        if not regions:
            db.session.add(GeneralObservation(
                frame_id=frame.id, label="Unlocalized image", region_type="unlocalized",
                triage="unsupported", error=frame.error or "No valid regions",
            ))
        for index, (box, label, kind, confidence, version) in enumerate(regions):
            filename = f"crop-{frame.sequence}-{index}.png"
            save_png(folder / filename, image.crop(box))
            x1, y1, x2, y2 = box
            db.session.add(GeneralObservation(
                frame_id=frame.id, label=label, crop=filename, region_type=kind,
                box=[x1 / image.width, y1 / image.height, x2 / image.width, y2 / image.height],
                detector_confidence=confidence, detector_version=version,
            ))
        frame.localized = True
        db.session.commit()
    return True


def annotate(frame, folder):
    from .ai.general import blend_evidence

    import numpy as np

    if not frame.filename:
        return
    image = read_png(folder / frame.filename)
    boxes = []
    for observation in frame.observations:
        if not observation.box:
            continue
        box = tuple(round(value * dimension) for value, dimension in
                    zip(observation.box, (image.width, image.height, image.width, image.height)))
        if observation.raw_map:
            values = np.load(folder / observation.raw_map, allow_pickle=False)
            blend_evidence(image, box, values)
        boxes.append((box, observation))
    draw = ImageDraw.Draw(image)
    for box, observation in boxes:
        color = "#73dcff" if observation.region_type == "detected" else "#f5ca60"
        draw.rectangle(box, outline=color, width=2)
        label = f"#{observation.id} {observation.label}"
        draw.text((box[0] + 3, box[1] + 3), label, fill=color, stroke_width=2, stroke_fill="#101010")
    frame.annotated = f"annotated-{frame.sequence}.png"
    save_png(folder / frame.annotated, image)


def score_observations(run, folder, directory):
    import numpy as np

    labels = {}
    for frame in run.frames:
        for observation in frame.observations:
            if observation.triage is None:
                prompt = run.prompt
                if not prompt and observation.region_type == "detected":
                    prompt = observation.label
                labels.setdefault(prompt, []).append(observation)
    used = sum(
        observation.score is not None
        for frame in run.frames for observation in frame.observations
    )
    references = [read_png(folder / ref) for ref in run.references]
    engine = None
    error = None
    for prompt, items in labels.items():
        if cancelled(run):
            return False
        if used < MAX_INFERENCES and error is None:
            try:
                if engine is None:
                    engine = WinClip(directory, prompt, references)
                else:
                    engine.set_prompt(prompt)
            except ModelUnavailable as unavailable:
                error = str(unavailable)
        for observation in items:
            if cancelled(run):
                return False
            if used >= MAX_INFERENCES:
                observation.triage = "unsupported"
                observation.error = "Session reached the 60-region anomaly scoring limit"
            elif engine is None:
                observation.triage = "unsupported"
                observation.error = error
            else:
                used += 1
                try:
                    crop = read_png(folder / observation.crop)
                    score, values, elapsed = engine.predict(crop)
                    asset = f"map-{observation.id}.npy"
                    with (folder / asset).open("wb") as file:
                        np.save(file, values, allow_pickle=False)
                    observation.raw_map = asset
                    strength = blend_evidence(crop, (0, 0, crop.width, crop.height), values)
                    observation.heatmap = f"heatmap-{observation.id}.png"
                    save_png(folder / observation.heatmap, strength)
                    observation.score = score
                    observation.elapsed_ms = elapsed
                    observation.model_version = WINCLIP_VERSION
                    observation.checkpoint_version = engine.checkpoint
                    observation.triage = "uncertain"
                except Exception:
                    current_app.logger.exception("General observation %s failed", observation.id)
                    observation.error = "Anomaly scoring failed for this region"
                    observation.triage = "unsupported"
            db.session.commit()
    del engine
    for frame in run.frames:
        if cancelled(run):
            return False
        if frame.annotated is None:
            annotate(frame, folder)
            db.session.commit()
    return True


def process_next():
    """Work on one run, with a cross-process compute reservation and resume points."""
    run = GeneralSession.query.filter(GeneralSession.status.in_(("queued", "running"))).order_by(GeneralSession.id).first()
    if run is None:
        return False
    run_id = run.id
    db.session.rollback()
    try:
        with compute_slot():
            db.session.expire_all()
            run = db.session.get(GeneralSession, run_id)
            if run.status not in {"queued", "running"} or cancelled(run):
                return True
            # The specialized path keeps one checkpoint cached. Drop it before
            # constructing any general model, while inference is excluded.
            inspections.engine = None
            inspections.engine_key = None
            run.status = "running"
            db.session.commit()
            folder = work_folder(run_id)
            directory = Path(current_app.config["GENERAL_MODEL_FOLDER"])
            try:
                if run.video and not stage_video(run, folder):
                    return True
                if not stage_regions(run, folder, directory) or not score_observations(run, folder, directory):
                    return True
                if not cancelled(run):
                    run.status = "completed"
                    db.session.commit()
            except Exception as error:
                db.session.rollback()
                current_app.logger.exception("General session %s failed", run_id)
                run.status = "failed"
                run.error = str(error) if isinstance(error, ModelUnavailable) else "Session processing failed; see local logs"
                db.session.commit()
    except ComputeBusy:
        return False
    return True


def worker(app):
    while True:
        try:
            with app.app_context():
                processed = process_next()
        except Exception:
            app.logger.exception("General worker could not claim the next session")
            processed = False
        if not processed:
            sleep(1)


def start_worker():
    app = current_app._get_current_object()
    if not app.config.get("GENERAL_WORKER", not app.testing):
        return
    with start_lock:
        thread = app.extensions.get("qv-general-worker")
        if thread is None or not thread.is_alive():
            app.extensions["qv-general-worker"] = thread = Thread(target=worker, args=(app,), daemon=True)
            thread.start()
