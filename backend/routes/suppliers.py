
import uuid

from flask import Blueprint, jsonify, request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Supplier

suppliers_bp = Blueprint(
    "suppliers",
    __name__,
    url_prefix="/api/suppliers",
)


def serialize(supplier):
    return {
        "id": supplier.id,
        "supplier_code": supplier.supplier_code,
        "name": supplier.name,
        "email": supplier.email,
        "phone": supplier.phone,
        "address": supplier.address,
        "status": supplier.status,
        "batch_count": len(supplier.batches),
        "created_at": supplier.created_at.isoformat(),
    }


def validate(data):
    if not isinstance(data, dict):
        return "Invalid JSON object"

    limits = {
        "name": 150,
        "email": 150,
        "phone": 30,
        "address": 1000,
    }

    for field, limit in limits.items():
        if field in data:
            value = data[field]

            if not isinstance(value, str):
                return f"{field} must be text"

            if len(value.strip()) > limit:
                return f"{field} exceeds {limit} characters"

    if "name" in data and not data["name"].strip():
        return "Supplier name is required"

    if "status" in data:
        if not isinstance(data["status"], str):
            return "Invalid supplier status"

        data["status"] = data["status"].strip().capitalize()

        if data["status"] not in ("Active", "Inactive"):
            return "Invalid supplier status"

    return None


@suppliers_bp.get("")
def list_suppliers():

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip().capitalize()

    if status == "All":
        status = ""

    query = Supplier.query

    if search:
        pattern = f"%{search}%"

        query = query.filter(
            or_(
                Supplier.name.ilike(pattern),
                Supplier.supplier_code.ilike(pattern),
                Supplier.email.ilike(pattern),
            )
        )

    if status:
        if status not in ("Active", "Inactive"):
            return jsonify({"error": "Invalid status"}), 400

        query = query.filter_by(status=status)

    suppliers = query.order_by(
        Supplier.created_at.desc()
    ).all()

    return jsonify([serialize(s) for s in suppliers])


@suppliers_bp.post("")
def create_supplier():

    data = request.get_json(silent=True)

    error = validate(data)

    if error:
        return jsonify({"error": error}), 400

    if not data.get("name", "").strip():
        return jsonify({
            "error": "Supplier name is required"
        }), 400

    supplier = Supplier(
        supplier_code=f"SUP-{uuid.uuid4().hex[:10].upper()}",
        name=data["name"].strip(),
        email=data.get("email", "").strip(),
        phone=data.get("phone", "").strip(),
        address=data.get("address", "").strip(),
        status="Active",
    )

    db.session.add(supplier)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Supplier could not be registered"
        }), 409

    return jsonify(serialize(supplier)), 201


@suppliers_bp.get("/<int:supplier_id>")
def get_supplier(supplier_id):

    supplier = db.session.get(Supplier, supplier_id)

    if supplier is None:
        return jsonify({"error": "Supplier not found"}), 404

    return jsonify(serialize(supplier))


@suppliers_bp.patch("/<int:supplier_id>")
def update_supplier(supplier_id):

    supplier = db.session.get(Supplier, supplier_id)

    if supplier is None:
        return jsonify({"error": "Supplier not found"}), 404

    data = request.get_json(silent=True)

    error = validate(data)

    if error:
        return jsonify({"error": error}), 400

    for field in ["name", "email", "phone", "address", "status"]:
        if field in data:
            setattr(supplier, field, data[field].strip())

    db.session.commit()

    return jsonify(serialize(supplier))
