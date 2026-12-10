
import uuid

from datetime import date

from flask import Blueprint, jsonify, request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Batch, Supplier, Product, utc_now
from .products import ready_profile


batches_bp = Blueprint(
    "batches",
    __name__,
    url_prefix="/api/batches",
)

STATUSES = [
    "Dispatched",
    "In transit",
    "Received",
]

TRANSITIONS = {
    "Dispatched": "In transit",
    "In transit": "Received",
}


def serialize(batch):

    return {
        "id": batch.id,
        "batch_code": batch.batch_code,
        "supplier_id": batch.supplier_id,
        "supplier_name": batch.supplier.name,
        "supplier_code": batch.supplier.supplier_code,
        "product_name": batch.product_name,
        "product_id": batch.product_id,
        "product_category": (
            batch.product.category if batch.product else None
        ),
        "model_ready": ready_profile(batch.product) is not None,
        "quantity": batch.quantity,
        "manufacture_date": (
            batch.manufacture_date.isoformat()
        ),
        "delivery_status": batch.delivery_status,
        "dispatched_at": (
            batch.dispatched_at.isoformat()
            if batch.dispatched_at else None
        ),
        "received_at": (
            batch.received_at.isoformat()
            if batch.received_at else None
        ),
        "created_at": batch.created_at.isoformat(),
        "inspection_count": len(batch.inspections),
        "can_inspect": (
            batch.delivery_status == "Received"
            and ready_profile(batch.product) is not None
        ),
    }


@batches_bp.get("")
def list_batches():

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    supplier_id = request.args.get("supplier_id")

    query = Batch.query.join(Supplier)

    if search:

        pattern = f"%{search}%"

        query = query.filter(
            or_(
                Batch.batch_code.ilike(pattern),
                Batch.product_name.ilike(pattern),
                Supplier.name.ilike(pattern),
            )
        )

    if status:

        if status not in STATUSES:
            return jsonify({
                "error": "Invalid delivery status"
            }), 400

        query = query.filter(
            Batch.delivery_status == status
        )

    if supplier_id:

        try:
            supplier_id = int(supplier_id)
        except ValueError:
            return jsonify({
                "error": "Invalid supplier ID"
            }), 400

        query = query.filter(
            Batch.supplier_id == supplier_id
        )

    batches = query.order_by(
        Batch.created_at.desc()
    ).all()

    return jsonify([
        serialize(batch) for batch in batches
    ])


@batches_bp.post("")
def create_batch():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON object"
        }), 400

    required = [
        "supplier_id",
        "quantity",
        "manufacture_date",
    ]

    for field in required:

        if field not in data:
            return jsonify({
                "error": f"{field} is required"
            }), 400

    supplier_id = data["supplier_id"]

    if type(supplier_id) is not int or supplier_id <= 0:
        return jsonify({
            "error": "Invalid supplier ID"
        }), 400

    supplier = db.session.get(
        Supplier, supplier_id
    )

    if supplier is None:
        return jsonify({
            "error": "Supplier not found"
        }), 404

    if supplier.status != "Active":
        return jsonify({
            "error": "Supplier is inactive"
        }), 400

    product_id = data.get("product_id")
    product = None

    if product_id is not None:

        if type(product_id) is not int or product_id <= 0:
            return jsonify(error="Invalid product ID"), 400

        product = db.session.get(Product, product_id)

        if product is None:
            return jsonify(error="Product not found"), 404

        if product.status != "Active":
            return jsonify(error="Product is inactive"), 400

        product_name = product.name

    else:
        product_name = data.get("product_name")

        if isinstance(product_name, str):

            aliases = {
                "water bottle",
                "water bottle 500ml",
                "plastic water bottle",
                "bottle",
            }

            if product_name.strip().lower() in aliases:

                product = Product.query.filter_by(
                    sku="QV-BTL-001",
                    status="Active",
                ).first()


    if (
        not isinstance(product_name, str)
        or not product_name.strip()
        or len(product_name.strip()) > 150
    ):
        return jsonify({
            "error": "Invalid product name"
        }), 400

    quantity = data["quantity"]

    if (
        type(quantity) is not int
        or quantity <= 0
        or quantity > 2147483647
    ):
        return jsonify({
            "error": "Quantity must be a positive integer"
        }), 400

    try:

        manufacture_date = date.fromisoformat(
            data["manufacture_date"]
        )

    except (ValueError, TypeError):

        return jsonify({
            "error": "Use manufacture date YYYY-MM-DD"
        }), 400

    if manufacture_date > date.today():

        return jsonify({
            "error": "Manufacture date cannot be in the future"
        }), 400

    batch = Batch(
        batch_code=(
            f"BATCH-{uuid.uuid4().hex[:10].upper()}"
        ),
        supplier_id=supplier.id,
        product_name=product_name.strip(),
        product_id=product.id if product else None,
        quantity=quantity,
        manufacture_date=manufacture_date,
        delivery_status="Dispatched",
    )

    db.session.add(batch)

    try:

        db.session.commit()

    except IntegrityError:

        db.session.rollback()

        return jsonify({
            "error": "Batch could not be registered"
        }), 409

    return jsonify(serialize(batch)), 201


@batches_bp.get("/<int:batch_id>")
def get_batch(batch_id):

    batch = db.session.get(Batch, batch_id)

    if batch is None:
        return jsonify({
            "error": "Batch not found"
        }), 404

    return jsonify(serialize(batch))


@batches_bp.patch("/<int:batch_id>/status")
def update_status(batch_id):

    batch = db.session.get(Batch, batch_id)

    if batch is None:
        return jsonify({
            "error": "Batch not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON object"
        }), 400

    new_status = data.get("delivery_status")

    if new_status not in STATUSES:
        return jsonify({
            "error": "Invalid delivery status"
        }), 400

    current_status = batch.delivery_status

    if new_status == current_status:
        return jsonify(serialize(batch))

    if TRANSITIONS.get(current_status) != new_status:

        return jsonify({
            "error": (
                f"Cannot move from {current_status} "
                f"to {new_status}"
            )
        }), 409

    batch.delivery_status = new_status

    if new_status == "Received":
        batch.received_at = utc_now()

    db.session.commit()

    return jsonify(serialize(batch))
