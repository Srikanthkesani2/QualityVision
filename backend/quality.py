"""Evidence-based batch assessment, derived from existing review decisions."""
from collections import defaultdict

from .extensions import db
from .models import (
    BatchPolicy, DeliveryEvent, GeneralFrame, GeneralObservation, GeneralSession,
    Inspection, SessionItem, UnitEvidence,
)

LIMITS = {
    "min_coverage": 0.8,
    "max_defect_rate": 0.05,
    "discrepancy_tolerance": 0,
    "hold_confirmed_observations": 1,
}
HOLD = "Hold for review"
FURTHER = "Needs further inspection"
ELIGIBLE = "Eligible for human acceptance review"


def category_of(batch):
    return (batch.product.category.strip().casefold() or "unclassified") if batch.product else "unclassified"


def policy_for(category):
    row = BatchPolicy.query.filter_by(category=category).order_by(BatchPolicy.version.desc()).first()
    return {
        "category": category, "version": row.version if row else 0,
        "limits": row.limits if row else LIMITS,
    }


def batch_observations(batch_id):
    from .routes.general_sessions import observation_details

    specialized = db.session.query(Inspection, SessionItem).outerjoin(
        SessionItem, SessionItem.inspection_id == Inspection.id,
    ).filter(Inspection.batch_id == batch_id).order_by(Inspection.id).all()
    result = [{
        "engine": "specialized", "id": item.id, "label": item.inspection_code,
        "decision": item.manual_decision, "notes": item.notes, "ai_status": item.ai_status,
        "observed_at": item.created_at.isoformat(), "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
        "timestamp_ms": association.timestamp_ms if association else None,
        "model_version": item.model_version, "crop_url": f"/api/inspections/{item.id}/image/original",
        "heatmap_url": f"/api/inspections/{item.id}/image/heatmap", "original_url": None,
        "annotated_url": None,
    } for item, association in specialized]
    general = db.session.query(GeneralObservation, GeneralFrame, GeneralSession).join(
        GeneralFrame, GeneralFrame.id == GeneralObservation.frame_id,
    ).join(GeneralSession, GeneralSession.id == GeneralFrame.session_id).filter(
        GeneralSession.batch_id == batch_id,
    ).order_by(GeneralObservation.id).all()
    for item, frame, run in general:
        view = observation_details(item, run.id)
        prefix = f"/api/inspection-sessions/general/{run.id}/evidence/"
        result.append({
            "engine": "general", "id": item.id, "label": item.label, "decision": item.manual_decision,
            "notes": item.notes, "ai_status": item.triage, "observed_at": run.created_at.isoformat(),
            "reviewed_at": None, "timestamp_ms": frame.timestamp_ms, "model_version": item.model_version,
            "crop_url": view["crop_url"], "heatmap_url": view["heatmap_url"],
            "original_url": prefix + frame.filename if frame.filename else None,
            "annotated_url": prefix + frame.annotated if frame.annotated else None,
        })
    return result


def observation_key(observation):
    return observation["engine"], observation["id"]


def assess(batch):
    category = category_of(batch)
    policy = policy_for(category)
    limits = policy["limits"]
    observations = batch_observations(batch.id)
    links = {}
    for link in UnitEvidence.query.filter_by(batch_id=batch.id):
        key = ("specialized", link.inspection_id) if link.inspection_id else ("general", link.general_id)
        links[key] = link.unit_code

    units = defaultdict(set)
    confirmed = ai_flagged = uncertain = reviewed = mapped = 0
    for item in observations:
        decision = item["decision"]
        confirmed += decision == "Rejected"
        reviewed += decision in {"Accepted", "Rejected"}
        ai_flagged += item["ai_status"] == "Needs review"
        uncertain += item["ai_status"] in {"uncertain", "unsupported"} or item["ai_status"] is None
        code = links.get(observation_key(item))
        item["unit_code"] = code
        if code and decision in {"Accepted", "Rejected"}:
            units[code].add(decision)
            mapped += 1
    receipt = DeliveryEvent.query.filter_by(batch_id=batch.id, stage="Received").first()
    actual = receipt.actual_quantity if receipt else None
    verified = len(units)
    defective = sum("Rejected" in decisions for decisions in units.values())
    inconsistent = actual is not None and verified > actual
    measurable = actual is not None and 0 < verified <= actual
    coverage = verified / actual if measurable else None
    defect_rate = defective / verified if verified and not inconsistent else None
    uninspected = actual - verified if measurable and mapped == len(observations) else None
    discrepancy = actual - batch.quantity if actual is not None else None
    blockers = []
    if inconsistent:
        blockers.append("Verified unit IDs exceed the actual received quantity. Reconcile the receipt or assignments.")
    if discrepancy is not None and abs(discrepancy) > limits["discrepancy_tolerance"]:
        blockers.append("The receipt discrepancy exceeds the category policy tolerance.")
    if confirmed >= limits["hold_confirmed_observations"]:
        blockers.append("Human-confirmed defect observations reached the category hold threshold.")
    if defect_rate is not None and defect_rate > limits["max_defect_rate"]:
        blockers.append("The defect rate among verified reviewed units exceeds the policy limit.")
    if blockers:
        recommendation = HOLD
        reasons = blockers
    else:
        reasons = []
        if batch.delivery_status != "Received":
            reasons.append("The batch has not been received.")
        if coverage is None:
            reasons.append("Coverage requires an actual receipt quantity and explicitly linked, reviewed physical units.")
        elif coverage < limits["min_coverage"]:
            reasons.append("Verified unit coverage is below the category policy minimum.")
        if any(item["decision"] == "Pending" for item in observations):
            reasons.append("Some observations still await human review.")
        recommendation = FURTHER if reasons else ELIGIBLE
        if not reasons:
            reasons = ["Current recorded coverage, review and receipt evidence meet the policy for human review."]

    return {
        "batch_id": batch.id, "batch_code": batch.batch_code, "category": category, "policy": policy,
        "expected_quantity": batch.quantity, "actual_quantity": actual, "quantity_difference": discrepancy,
        "verified_units": verified or None, "confirmed_defective_units": defective if verified else None,
        "coverage": coverage, "observed_unit_defect_rate": defect_rate, "uninspected_units": uninspected,
        "recommendation": recommendation, "reasons": reasons, "observations": observations,
        "unit_evidence_inconsistent": inconsistent,
        "counts": {
            "observations": len(observations), "reviewed_observations": reviewed,
            "human_confirmed_defects": confirmed, "ai_flagged": ai_flagged, "uncertain": uncertain,
        },
    }


def supplier_summary():
    from .models import Batch

    groups = {}
    for batch in Batch.query.order_by(Batch.id):
        record = assess(batch)
        key = (batch.supplier_id, record["category"])
        group = groups.setdefault(key, {
            "supplier_id": batch.supplier_id, "supplier": batch.supplier.name, "category": key[1],
            "batches": 0, "measured_receipts": 0, "shortage": 0, "excess": 0,
            "reviewed_observations": 0, "confirmed_observations": 0, "verified_units": 0,
            "confirmed_defective_units": 0, "held_batches": 0, "trend": {},
        })
        group["batches"] += 1
        held = record["recommendation"] == HOLD
        group["held_batches"] += held
        delta = record["quantity_difference"]
        if delta is not None:
            group["measured_receipts"] += 1
            group["shortage"] += max(-delta, 0)
            group["excess"] += max(delta, 0)
        group["reviewed_observations"] += record["counts"]["reviewed_observations"]
        group["confirmed_observations"] += record["counts"]["human_confirmed_defects"]
        units, defects = record["verified_units"] or 0, record["confirmed_defective_units"] or 0
        if record["unit_evidence_inconsistent"]:
            units, defects = 0, 0
        group["verified_units"] += units
        group["confirmed_defective_units"] += defects
        if batch.received_at:
            month = batch.received_at.strftime("%Y-%m")
            trend = group["trend"].setdefault(month, {
                "month": month, "received_batches": 0, "verified_units": 0, "confirmed_defective_units": 0,
            })
            trend["received_batches"] += 1
            trend["verified_units"] += units
            trend["confirmed_defective_units"] += defects

    def rate(row):
        return row["confirmed_defective_units"] / row["verified_units"] if row["verified_units"] else None

    for group in groups.values():
        group["observed_unit_defect_rate"] = rate(group)
        group["trend"] = [{**value, "observed_unit_defect_rate": rate(value)}
                          for _, value in sorted(group["trend"].items())]
    return list(groups.values())
