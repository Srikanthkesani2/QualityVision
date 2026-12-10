from pathlib import Path

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Product, ModelProfile

ROOT = Path(__file__).resolve().parents[2]

products_bp = Blueprint(
    "products",
    __name__,
    url_prefix="/api/products",
)


def ready_profile(product):

    if product is None or product.status != "Active":
        return None

    profiles = ModelProfile.query.filter_by(
        product_id=product.id,
        status="Ready",
    ).all()

    if len(profiles) != 1:
        return None

    profile = profiles[0]

    if not all(
        (ROOT / path).is_file()
        for path in (
            profile.checkpoint_path,
            profile.calibration_path,
        )
    ):
        return None

    return profile


def serialize(product):

    profile = ready_profile(product)

    return {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "category": product.category,
        "description": product.description,
        "status": product.status,
        "model_ready": profile is not None,
        "model_version": (
            profile.model_version if profile else None
        ),
        "capture_guidelines": (
            profile.capture_guidelines if profile else None
        ),
        "batch_count": len(product.batches),
    }


@products_bp.get("")
def list_products():

    query = Product.query

    status = request.args.get("status")

    if status:
        if status not in ("Active", "Inactive"):
            return jsonify(error="Invalid status"), 400
        query = query.filter_by(status=status)

    return jsonify([
        serialize(product)
        for product in query.order_by(Product.name).all()
    ])


@products_bp.get("/<int:product_id>")
def get_product(product_id):

    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify(error="Product not found"), 404

    return jsonify(serialize(product))


@products_bp.post("")
def create_product():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Invalid JSON"), 400

    values = {}

    for field, limit in (
        ("sku", 50),
        ("name", 150),
        ("category", 50),
    ):
        value = data.get(field)

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value.strip()) > limit
        ):
            return jsonify(
                error=f"Invalid {field}"
            ), 400

        values[field] = value.strip()

    description = data.get("description", "")

    if not isinstance(description, str) or len(description) > 2000:
        return jsonify(error="Invalid description"), 400

    values["sku"] = values["sku"].upper()

    product = Product(
        **values,
        description=description,
        status="Active",
    )

    db.session.add(product)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="SKU already exists"), 409

    return jsonify(serialize(product)), 201


@products_bp.patch("/<int:product_id>")
def update_product(product_id):

    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify(error="Product not found"), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Invalid JSON"), 400

    for field, limit in (
        ("name", 150),
        ("description", 2000),
    ):
        if field in data:

            value = data[field]

            if (
                not isinstance(value, str)
                or len(value.strip()) > limit
                or (field == "name" and not value.strip())
            ):
                return jsonify(
                    error=f"Invalid {field}"
                ), 400

            setattr(product, field, value.strip())

    if "status" in data:

        if data["status"] not in ("Active", "Inactive"):
            return jsonify(error="Invalid status"), 400

        product.status = data["status"]

    db.session.commit()

    return jsonify(serialize(product))
