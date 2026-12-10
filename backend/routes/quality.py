import csv
from io import BytesIO, StringIO
from pathlib import Path
import re
from textwrap import wrap

from flask import Blueprint, Response, current_app, jsonify, request, send_file
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..general_inspection import work_folder
from ..models import Batch, BatchPolicy, GeneralObservation, Inspection, NonconformanceReport, UnitEvidence
from ..quality import LIMITS, assess, batch_observations, observation_key, policy_for, supplier_summary
from .reports import safe_csv

quality_bp = Blueprint("quality", __name__, url_prefix="/api/quality")


@quality_bp.get("/batches/<int:batch_id>")
def assessment(batch_id):
    batch = db.session.get(Batch, batch_id)
    return jsonify(assess(batch)) if batch else (jsonify(error="Batch not found"), 404)


@quality_bp.post("/policies")
def add_policy():
    payload = request.get_json(silent=True)
    category = payload.get("category") if isinstance(payload, dict) else None
    if not isinstance(category, str) or not category.strip() or len(category) > 80:
        return jsonify(error="A category is required"), 400
    category = category.strip().casefold()
    limits = payload.get("limits")
    if not isinstance(limits, dict) or limits.keys() != LIMITS.keys():
        return jsonify(error="Supply all category policy limits"), 400
    for name in ("min_coverage", "max_defect_rate"):
        value = limits[name]
        if type(value) not in (int, float) or not 0 <= value <= 1:
            return jsonify(error="Coverage and defect rate must be between zero and one"), 400
    for name, minimum in (("discrepancy_tolerance", 0), ("hold_confirmed_observations", 1)):
        value = limits[name]
        if type(value) is not int or not minimum <= value <= 1_000_000:
            return jsonify(error="Invalid discrepancy or hold limit"), 400
    active = policy_for(category)
    if payload.get("base_version") != active["version"]:
        return jsonify(error="The policy changed. Refresh before saving."), 409
    db.session.add(BatchPolicy(category=category, limits=limits, version=active["version"] + 1))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="The policy changed. Refresh before saving."), 409
    return jsonify(policy_for(category)), 201


@quality_bp.put("/batches/<int:batch_id>/unit-evidence")
def link_unit(batch_id):
    batch = db.session.get(Batch, batch_id)
    if batch is None:
        return jsonify(error="Batch not found"), 404
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="A reviewed observation and physical unit ID are required"), 400
    engine, item_id, code = (payload.get(key) for key in ("engine", "observation_id", "unit_code"))
    if not isinstance(engine, str) or engine not in {"general", "specialized"} or type(item_id) is not int:
        return jsonify(error="A valid observation is required"), 400
    if not isinstance(code, str) or (code.strip() and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. /-]{0,79}", code.strip())):
        return jsonify(error="Use a physical unit ID of at most 80 letters, digits or separators"), 400
    item = next((entry for entry in batch_observations(batch_id) if observation_key(entry) == (engine, item_id)), None)
    if item is None:
        return jsonify(error="Observation does not belong to this batch"), 404
    if code.strip() and (batch.delivery_status != "Received" or item["decision"] not in {"Accepted", "Rejected"}):
        return jsonify(error="Confirm the receipt and save the human review before linking a unit"), 409
    column = "inspection_id" if engine == "specialized" else "general_id"
    values = {column: item_id}
    link = UnitEvidence.query.filter_by(**values).first()
    if link and not code.strip():
        db.session.delete(link)
    elif code.strip():
        if link is None:
            link = UnitEvidence(batch_id=batch_id, **values)
            db.session.add(link)
        link.unit_code = code.strip().upper()
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="The observation link changed. Refresh and retry."), 409
    return jsonify(assess(batch))


@quality_bp.get("/suppliers")
def suppliers():
    return jsonify(groups=supplier_summary())


def incident_view(row):
    return {**row.snapshot, "id": row.id, "number": f"NCR-{row.id:06d}", "created_at": row.created_at.isoformat()}


@quality_bp.get("/batches/<int:batch_id>/incidents")
def incidents(batch_id):
    if db.session.get(Batch, batch_id) is None:
        return jsonify(error="Batch not found"), 404
    rows = NonconformanceReport.query.filter_by(batch_id=batch_id).order_by(NonconformanceReport.id.desc()).all()
    return jsonify([incident_view(row) for row in rows])


@quality_bp.post("/batches/<int:batch_id>/incidents")
def create_incident(batch_id):
    batch = db.session.get(Batch, batch_id)
    if batch is None:
        return jsonify(error="Batch not found"), 404
    payload = request.get_json(silent=True)
    selection = payload.get("observations") if isinstance(payload, dict) else None
    if not isinstance(selection, list) or not 1 <= len(selection) <= 50:
        return jsonify(error="Select between one and fifty confirmed defect observations"), 400
    keys = set()
    for selected in selection:
        if (not isinstance(selected, dict) or not isinstance(selected.get("engine"), str)
                or selected["engine"] not in {"general", "specialized"} or type(selected.get("id")) is not int):
            return jsonify(error="Invalid observation selection"), 400
        keys.add(observation_key(selected))
    result = assess(batch)
    findings = [item for item in result.pop("observations") if observation_key(item) in keys]
    if len(findings) != len(keys) or any(item["decision"] != "Rejected" for item in findings):
        return jsonify(error="An NCR can contain only manually confirmed defects from this batch"), 409
    snapshot = {
        **result, "findings": findings,
        "supplier": batch.supplier.name, "supplier_code": batch.supplier.supplier_code,
        "product": batch.product_name, "sku": batch.product.sku if batch.product else None,
        "follow_up": "Hold affected units for human review, document the nonconformance and agree corrective action with the supplier.",
    }
    report = NonconformanceReport(batch_id=batch_id, snapshot=snapshot)
    db.session.add(report)
    db.session.commit()
    return jsonify(incident_view(report)), 201


def path_in(folder, filename):
    if not filename or Path(filename).name != filename:
        return None
    base = Path(folder).resolve()
    path = (base / filename).resolve()
    return path if path.is_relative_to(base) and path.is_file() else None


def thumbnails(finding, batch_id):
    """Resolve known observation assets from local records, never URLs or PDF input."""
    if finding["engine"] == "specialized":
        item = db.session.get(Inspection, finding["id"])
        if item and item.batch_id == batch_id:
            return (
                path_in(current_app.config["UPLOAD_FOLDER"], item.original_image),
                path_in(current_app.config["HEATMAP_FOLDER"], item.heatmap_image),
            )
    else:
        item = db.session.get(GeneralObservation, finding["id"])
        if item:
            from ..models import GeneralFrame, GeneralSession

            frame = db.session.get(GeneralFrame, item.frame_id)
            run = db.session.get(GeneralSession, frame.session_id)
            if run.batch_id == batch_id:
                folder = work_folder(run.id)
                return path_in(folder, item.crop), path_in(folder, item.heatmap)
    return None, None


def pdf_report(data):
    from PIL import Image
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    output = BytesIO()
    canvas = Canvas(output, pagesize=(595, 842), invariant=True)
    canvas.setTitle(data["number"])
    y = 800

    def text(value, bold=False):
        nonlocal y
        clean = " ".join(str(value).split())
        for line in wrap(clean, width=92) or [""]:
            if y < 50:
                canvas.showPage()
                y = 800
            canvas.setFont("Helvetica-Bold" if bold else "Helvetica", 10)
            canvas.drawString(40, y, line)
            y -= 14

    text(f'{data["number"]}  |  Quality Vision nonconformance report', True)
    text(f'Creation time UTC: {data["created_at"]}')
    text(f'Batch: {data["batch_code"]} ({data["batch_id"]}) | Supplier: {data["supplier"]} ({data["supplier_code"]})')
    text(f'Product: {data["product"]} | SKU: {data["sku"] or "unrecorded"}')
    text(f'Expected: {data["expected_quantity"]} | Received: {data["actual_quantity"] if data["actual_quantity"] is not None else "unrecorded"} | Verified units: {data["verified_units"] or "not measurable"}')
    text(f'Policy: {data["category"]} v{data["policy"]["version"]} | Recommendation: {data["recommendation"]}')
    text(data["follow_up"])
    text("These are snapshots of recorded human decisions. Heatmaps show model responses.", True)
    for index, finding in enumerate(data["findings"]):
        y -= 10
        timestamp = finding["timestamp_ms"]
        text(f'{finding["engine"]} #{finding["id"]} | {finding["label"]} | Unit: {finding["unit_code"] or "unassigned"}', True)
        text(f'Observed UTC: {finding["observed_at"]} | Source offset: {timestamp if timestamp is not None else "not applicable"} ms')
        text(f'HUMAN CONFIRMED DEFECT | Model: {finding["model_version"] or "unrecorded"}')
        text(f'Reviewer notes: {finding["notes"] or "unrecorded"}')
        for field in ("original_url", "annotated_url", "crop_url", "heatmap_url"):
            if finding[field]:
                text(f'{field.removesuffix("_url")}: {finding[field]}')
        if index < 8:
            images = thumbnails(finding, data["batch_id"])
            if any(images):
                if y < 155:
                    canvas.showPage()
                    y = 800
                for column, path in enumerate(images):
                    if path:
                        try:
                            with Image.open(path) as image:
                                image.thumbnail((225, 100))
                                canvas.drawImage(ImageReader(image.convert("RGB")), 40 + column * 245, y - 100,
                                                 width=225, height=100, preserveAspectRatio=True, anchor="sw")
                        except (OSError, ValueError, Image.DecompressionBombError):
                            current_app.logger.warning("A stored NCR thumbnail could not be rendered")
                y -= 110
    canvas.save()
    output.seek(0)
    return output


@quality_bp.get("/incidents/<int:report_id>.<extension>")
def export_incident(report_id, extension):
    row = db.session.get(NonconformanceReport, report_id)
    if row is None or extension not in {"pdf", "csv"}:
        return jsonify(error="Report not found"), 404
    data = incident_view(row)
    filename = f'{data["number"]}.{extension}'
    if extension == "pdf":
        return send_file(pdf_report(data), as_attachment=True, download_name=filename, mimetype="application/pdf")
    buffer = StringIO()
    writer = csv.writer(buffer)
    batch_fields = ("number", "created_at", "batch_code", "supplier", "supplier_code", "product", "sku", "expected_quantity",
                    "actual_quantity", "verified_units", "category", "recommendation", "follow_up")
    item_fields = ("engine", "id", "label", "unit_code", "observed_at", "timestamp_ms", "model_version", "decision", "notes",
                   "original_url", "annotated_url", "crop_url", "heatmap_url")
    writer.writerow([*batch_fields, "policy_version", *item_fields])
    for item in data["findings"]:
        writer.writerow([safe_csv(value) for value in (
            *(data[key] for key in batch_fields), data["policy"]["version"], *(item[key] for key in item_fields),
        )])
    return Response(buffer.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
