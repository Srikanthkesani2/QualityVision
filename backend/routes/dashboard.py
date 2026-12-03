
from flask import Blueprint, jsonify
from sqlalchemy import func

from ..extensions import db
from ..models import Supplier, Batch, Inspection
from .inspections import serialize


dashboard_bp = Blueprint(
    "dashboard",
    __name__,
    url_prefix="/api/dashboard",
)


@dashboard_bp.get("")
def dashboard():

    total_suppliers = Supplier.query.count()

    active_suppliers = Supplier.query.filter_by(
        status="Active"
    ).count()

    total_batches = Batch.query.count()

    total_inspections = Inspection.query.count()

    delivery_status = {
        status: Batch.query.filter_by(
            delivery_status=status
        ).count()
        for status in [
            "Dispatched",
            "In transit",
            "Received",
        ]
    }

    ai_results = {
        status: Inspection.query.filter_by(
            ai_status=status
        ).count()
        for status in [
            "Looks normal",
            "Needs review",
        ]
    }

    decisions = {
        status: Inspection.query.filter_by(
            manual_decision=status
        ).count()
        for status in [
            "Pending",
            "Accepted",
            "Rejected",
        ]
    }

    reviewed = (
        decisions["Accepted"]
        + decisions["Rejected"]
    )

    acceptance_rate = (
        round(
            decisions["Accepted"] / reviewed * 100,
            2,
        )
        if reviewed else None
    )

    anomaly_rate = (
        round(
            ai_results["Needs review"]
            / total_inspections * 100,
            2,
        )
        if total_inspections else None
    )

    average_time = db.session.query(
        func.avg(Inspection.processing_time_ms)
    ).scalar()

    recent = Inspection.query.order_by(
        Inspection.created_at.desc()
    ).limit(5).all()

    daily = db.session.query(
        func.date(Inspection.created_at),
        func.count(Inspection.id),
    ).group_by(
        func.date(Inspection.created_at)
    ).order_by(
        func.date(Inspection.created_at)
    ).all()

    return jsonify({
        "total_suppliers": total_suppliers,
        "active_suppliers": active_suppliers,
        "total_batches": total_batches,
        "total_inspections": total_inspections,
        "delivery_status": delivery_status,
        "ai_results": ai_results,
        "manual_decisions": decisions,
        "acceptance_rate": acceptance_rate,
        "anomaly_rate": anomaly_rate,
        "average_processing_time_ms": (
            round(float(average_time), 2)
            if average_time is not None else None
        ),
        "inspection_trend": [
            {
                "date": day,
                "count": count,
            }
            for day, count in daily
        ],
        "recent_inspections": [
            serialize(item) for item in recent
        ],
    })
