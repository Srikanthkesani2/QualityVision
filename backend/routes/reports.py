
import csv
import io

from flask import Blueprint, jsonify, Response

from ..extensions import db
from ..models import Batch, DeliveryEvent, GeneralSession, Inspection, InspectionSession, Product, Supplier
from .sessions import summary as session_summary
from .general_sessions import summary as general_summary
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

    flagged = sum(i.ai_status == "Needs review" for i in inspections)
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
            "ai_flagged": flagged,
            "needs_review": flagged,
        },
        "general_sessions": [general_summary(row) for row in GeneralSession.query.filter_by(batch_id=batch_id).all()],
        "sessions": [session_summary(row) for row in InspectionSession.query.filter_by(batch_id=batch_id).all()],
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
        "Session ID",
        "Video Timestamp (ms)",
        "Video Track",
    ])

    from ..models import SessionItem
    observations = {row.inspection_id: row for row in SessionItem.query.filter(SessionItem.inspection_id.is_not(None))}
    for item in items:
        observation = observations.get(item.id)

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
                observation.session_id if observation else None,
                observation.timestamp_ms if observation else None,
                observation.track_id if observation else None,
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


@reports_bp.get("/analytics")
def analytics():
    from sqlalchemy import case, func

    def inspection_counts():
        return (
            func.count(Inspection.id).label("observations"),
            func.sum(case((Inspection.ai_status == "Needs review", 1), else_=0)).label("ai_flagged"),
            func.sum(case((Inspection.manual_decision == "Accepted", 1), else_=0)).label("accepted"),
            func.sum(case((Inspection.manual_decision == "Rejected", 1), else_=0)).label("rejected"),
            func.sum(case((Inspection.manual_decision == "Pending", 1), else_=0)).label("pending"),
        )

    supplier_observations = db.session.query(Batch.supplier_id, *inspection_counts()).outerjoin(
        Inspection, Inspection.batch_id == Batch.id,
    ).group_by(Batch.supplier_id).subquery()
    delivery = db.session.query(
        Batch.supplier_id,
        func.count(Batch.id).label("batches"),
        func.sum(case((Batch.delivery_status == "Received", 1), else_=0)).label("received_batches"),
        func.count(DeliveryEvent.actual_quantity).label("measured_receipts"),
        func.sum(case((Batch.quantity > DeliveryEvent.actual_quantity, Batch.quantity - DeliveryEvent.actual_quantity), else_=0)).label("shortage"),
        func.sum(case((Batch.quantity < DeliveryEvent.actual_quantity, DeliveryEvent.actual_quantity - Batch.quantity), else_=0)).label("excess"),
    ).outerjoin(
        DeliveryEvent, (DeliveryEvent.batch_id == Batch.id) & (DeliveryEvent.stage == "Received"),
    ).group_by(Batch.supplier_id).subquery()
    supplier_columns = [getattr(table.c, key) for table in (delivery, supplier_observations)
                        for key in table.c.keys() if key != "supplier_id"]
    suppliers = db.session.query(
        Supplier.id, Supplier.name, *(func.coalesce(col, 0).label(col.name) for col in supplier_columns),
    ).outerjoin(delivery, Supplier.id == delivery.c.supplier_id).outerjoin(
        supplier_observations, Supplier.id == supplier_observations.c.supplier_id,
    ).order_by(Supplier.name)
    product_label = func.coalesce(Product.name, Batch.product_name)
    day = func.date(Inspection.created_at)
    trends = db.session.query(
        Batch.product_id, product_label.label("product"), day.label("date"), *inspection_counts(),
    ).select_from(Inspection).join(Batch).outerjoin(Product).group_by(
        Batch.product_id, product_label, day,
    ).order_by(day.desc(), product_label).limit(500)
    return jsonify(
        suppliers=[dict(row._mapping) for row in suppliers],
        product_trends=[dict(row._mapping) for row in trends],
    )
