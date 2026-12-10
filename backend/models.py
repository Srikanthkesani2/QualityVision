
from datetime import datetime, timezone

from .extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class Supplier(db.Model):

    __tablename__ = "suppliers"

    id = db.Column(
        db.Integer, primary_key=True
    )

    supplier_code = db.Column(
        db.String(30),
        unique=True,
        nullable=False,
    )

    name = db.Column(
        db.String(150), nullable=False
    )

    email = db.Column(db.String(150))

    phone = db.Column(db.String(30))

    address = db.Column(db.Text)

    status = db.Column(
        db.String(20),
        default="Active",
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    batches = db.relationship(
        "Batch",
        backref="supplier",
        lazy=True,
    )


class Batch(db.Model):

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=True,
    )

    product = db.relationship(
        "Product",
        backref="batches",
    )


    __tablename__ = "batches"

    id = db.Column(
        db.Integer, primary_key=True
    )

    batch_code = db.Column(
        db.String(40),
        unique=True,
        nullable=False,
    )

    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("suppliers.id"),
        nullable=False,
    )

    product_name = db.Column(
        db.String(150), nullable=False
    )

    quantity = db.Column(
        db.Integer, nullable=False
    )

    manufacture_date = db.Column(
        db.Date, nullable=False
    )

    delivery_status = db.Column(
        db.String(30),
        default="Dispatched",
        nullable=False,
    )

    dispatched_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
    )

    received_at = db.Column(
        db.DateTime(timezone=True)
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    inspections = db.relationship(
        "Inspection",
        backref="batch",
        lazy=True,
    )

    __table_args__ = (
        db.CheckConstraint(
            "quantity > 0",
            name="positive_batch_quantity",
        ),
        db.CheckConstraint(
            "delivery_status IN "
            "('Dispatched', 'In transit', 'Received')",
            name="valid_delivery_status",
        ),
    )


class Inspection(db.Model):

    __tablename__ = "inspections"

    id = db.Column(
        db.Integer, primary_key=True
    )

    inspection_code = db.Column(
        db.String(50),
        unique=True,
        nullable=False,
    )

    batch_id = db.Column(
        db.Integer,
        db.ForeignKey("batches.id"),
        nullable=False,
    )

    original_image = db.Column(
        db.String(300), nullable=False
    )

    heatmap_image = db.Column(
        db.String(300), nullable=False
    )

    anomaly_score = db.Column(
        db.Float, nullable=False
    )

    threshold = db.Column(
        db.Float, nullable=False
    )

    ai_status = db.Column(
        db.String(30), nullable=False
    )

    model_version = db.Column(
        db.String(100), nullable=False
    )

    processing_time_ms = db.Column(
        db.Float, nullable=False
    )

    manual_decision = db.Column(
        db.String(20),
        default="Pending",
        nullable=False,
    )

    notes = db.Column(db.Text)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    reviewed_at = db.Column(
        db.DateTime(timezone=True)
    )

    __table_args__ = (
        db.CheckConstraint(
            "ai_status IN "
            "('Looks normal', 'Needs review')",
            name="valid_ai_status",
        ),
        db.CheckConstraint(
            "manual_decision IN "
            "('Pending', 'Accepted', 'Rejected')",
            name="valid_manual_decision",
        ),
    )


class Product(db.Model):

    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)

    sku = db.Column(
        db.String(50), unique=True, nullable=False
    )

    name = db.Column(
        db.String(150), nullable=False
    )

    category = db.Column(
        db.String(50), nullable=False
    )

    description = db.Column(db.Text)

    reference_image = db.Column(db.String(300))

    status = db.Column(
        db.String(20),
        default="Active",
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    model_profiles = db.relationship(
        "ModelProfile",
        backref="product",
        lazy=True,
    )

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Active', 'Inactive')",
            name="valid_product_status",
        ),
    )


class ModelProfile(db.Model):

    __tablename__ = "model_profiles"

    id = db.Column(db.Integer, primary_key=True)

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=False,
    )

    model_version = db.Column(
        db.String(100), nullable=False
    )

    checkpoint_path = db.Column(
        db.String(300), nullable=False
    )

    calibration_path = db.Column(
        db.String(300), nullable=False
    )

    evaluation_path = db.Column(db.String(300))

    capture_guidelines = db.Column(db.Text)

    status = db.Column(
        db.String(20),
        default="Not ready",
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        db.UniqueConstraint(
            "product_id",
            "model_version",
            name="unique_product_model_version",
        ),
        db.CheckConstraint(
            "status IN ('Not ready', 'Ready', 'Retired')",
            name="valid_model_profile_status",
        ),
    )


class DeliveryEvent(db.Model):
    __tablename__ = "delivery_events"

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey("batches.id"), nullable=False)
    stage = db.Column(db.String(30), nullable=False)
    actual_quantity = db.Column(db.Integer)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (db.UniqueConstraint("batch_id", "stage"),)


class InspectionSession(db.Model):
    __tablename__ = "inspection_sessions"

    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey("batches.id"), nullable=False, index=True)
    profile_id = db.Column(db.Integer, db.ForeignKey("model_profiles.id"), nullable=False)
    mode = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    profile = db.relationship("ModelProfile")
    items = db.relationship("SessionItem", order_by="SessionItem.id")


class SessionItem(db.Model):
    __tablename__ = "inspection_session_items"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("inspection_sessions.id"), nullable=False, index=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey("inspections.id"), unique=True)
    filename = db.Column(db.String(64))
    label = db.Column(db.String(255), nullable=False)
    timestamp_ms = db.Column(db.Integer)
    track_id = db.Column(db.Integer)
    error = db.Column(db.String(255))
    inspection = db.relationship("Inspection")


class TrainingJob(db.Model):
    __tablename__ = "training_jobs"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    token = db.Column(db.String(32), unique=True, nullable=False)
    version = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Running")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
