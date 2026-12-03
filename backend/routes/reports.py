
import csv
import io

from flask import Blueprint, jsonify, Response

from ..extensions import db
from ..models import Batch, Inspection
from .inspections import serialize
from .batches import serialize as serialize_batch


reports_bp = Blueprint(
    "reports",
    __name__,
    url_prefix="/api/reports",
)


@reports_bp.get("/batch/<int:batch_id>")
def batch_report(batch_id):

    batch = db.session.get(Batch, batch_id)

    if batch is None:

        return jsonify({
            "error": "Batch not found"
        }), 404

    inspections = Inspection.query.filter_by(
        batch_id=batch_id
    ).order_by(
        Inspection.created_at.desc()
    ).all()

    return jsonify({
        "batch": serialize_batch(batch),
        "summary": {
            "total_inspections": len(inspections),
            "accepted": sum(
                i.manual_decision == "Accepted"
                for i in inspections
            ),
            "rejected": sum(
                i.manual_decision == "Rejected"
                for i in inspections
            ),
            "pending": sum(
                i.manual_decision == "Pending"
                for i in inspections
            ),
            "needs_review": sum(
                i.ai_status == "Needs review"
                for i in inspections
            ),
        },
        "inspections": [
            serialize(i) for i in inspections
        ],
        "disclaimer": (
            "Inspection results apply only to the "
            "submitted images and do not certify "
            "the entire batch or product authenticity."
        ),
    })


def safe_csv(value):

    if isinstance(value, str):

        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ):
            return "'" + value

    return value


@reports_bp.get("/inspections.csv")
def export_inspections():

    items = Inspection.query.order_by(
        Inspection.created_at.desc()
    ).all()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "Inspection Code",
        "Batch Code",
        "Product",
        "Supplier",
        "AI Status",
        "Anomaly Score",
        "Threshold",
        "Manual Decision",
        "Notes",
        "Model Version",
        "Processing Time (ms)",
        "Created At",
    ])

    for item in items:

        writer.writerow([
            safe_csv(value)
            for value in [
                item.inspection_code,
                item.batch.batch_code,
                item.batch.product_name,
                item.batch.supplier.name,
                item.ai_status,
                item.anomaly_score,
                item.threshold,
                item.manual_decision,
                item.notes or "",
                item.model_version,
                item.processing_time_ms,
                item.created_at.isoformat(),
            ]
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": (
                "attachment; "
                "filename=qualityvision_inspections.csv"
            )
        },
    )
