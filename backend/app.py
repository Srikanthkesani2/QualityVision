
from pathlib import Path

from flask import Flask, jsonify
from flask_cors import CORS

from sqlalchemy import event, text

from .config import Config, ROOT
from .extensions import db


def enable_foreign_keys(
    dbapi_connection,
    connection_record,
):

    cursor = dbapi_connection.cursor()

    cursor.execute("PRAGMA foreign_keys=ON")

    cursor.close()


def create_app(test_config=None):

    app = Flask(__name__)

    app.config.from_object(Config)

    if test_config is not None:
        app.config.update(test_config)

    app.json.sort_keys = False

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": [
                    "http://localhost:5173",
                    "http://127.0.0.1:5173",
                ]
            }
        },
    )

    directories = [
        ROOT / "instance",
        app.config["UPLOAD_FOLDER"],
        app.config["HEATMAP_FOLDER"],
        app.config["MODEL_FOLDER"],
        app.config["REFERENCE_FOLDER"],
        app.config["EVALUATION_FOLDER"],
    ]

    for directory in directories:

        Path(directory).mkdir(
            parents=True,
            exist_ok=True,
        )

    db.init_app(app)

    from . import models

    with app.app_context():

        event.listen(
            db.engine,
            "connect",
            enable_foreign_keys,
        )

        db.create_all()
        # The original single-product database predates this nullable link.
        with db.engine.begin() as conn:
            columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(batches)")}
            if "product_id" not in columns:
                conn.exec_driver_sql("ALTER TABLE batches ADD COLUMN product_id INTEGER REFERENCES products(id)")
            for table in ("inspection_sessions", "general_sessions"):
                columns = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
                if "capture_source" not in columns:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN capture_source VARCHAR(12) NOT NULL DEFAULT 'upload'",
                    )

        if app.config.get("SEED_BUILTINS", not app.testing):
            from .model_registry import seed_catalogue
            seed_catalogue()

    @app.get("/")
    def home():

        return jsonify({
            "application": "QualityVision",
            "message": "Backend is running",
            "version": "1.0.0",
        })

    @app.get("/api/health")
    def health():

        try:

            db.session.execute(
                text("SELECT 1")
            )

            database_status = "connected"

        except Exception:

            db.session.rollback()

            database_status = "disconnected"

        model_folder = Path(
            app.config["MODEL_FOLDER"]
        )

        evaluation_folder = Path(
            app.config["EVALUATION_FOLDER"]
        )

        model_exists = (
            model_folder / "patchcore_bottle_v1.pt"
        ).is_file()

        calibration_exists = (
            model_folder / "threshold.json"
        ).is_file()

        evaluation_exists = (
            evaluation_folder / "metrics.json"
        ).is_file()

        healthy = database_status == "connected"

        return jsonify({
            "application": "QualityVision",
            "status": (
                "healthy"
                if healthy
                else "degraded"
            ),
            "database": database_status,
            "model_file_exists": model_exists,
            "calibration_file_exists": calibration_exists,
            "evaluation_file_exists": evaluation_exists,
        }), 200 if healthy else 503

    @app.before_request
    def ensure_general_worker():
        from .general_inspection import start_worker
        start_worker()

    @app.before_request
    def set_session_upload_limit():
        from flask import request
        if request.endpoint in {"sessions.create", "training.upload"}:
            request.max_content_length = 32 * 1024 * 1024

    @app.errorhandler(413)
    def file_too_large(error):

        return jsonify({
            "error": "Upload exceeds the size limit for this operation"
        }), 413

    from .routes.suppliers import suppliers_bp
    from .routes.batches import batches_bp
    from .routes.inspections import inspections_bp
    from .routes.dashboard import dashboard_bp
    from .routes.reports import reports_bp
    from .routes.system import system_bp

    from .routes.products import products_bp
    app.register_blueprint(products_bp)
    from .routes.sessions import sessions_bp
    app.register_blueprint(sessions_bp)
    from .routes.general_sessions import general_bp
    app.register_blueprint(general_bp)
    from .routes.training import training_bp
    app.register_blueprint(training_bp)

    app.register_blueprint(suppliers_bp)
    app.register_blueprint(batches_bp)
    app.register_blueprint(inspections_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(reports_bp)
    from .routes.quality import quality_bp
    app.register_blueprint(quality_bp)
    app.register_blueprint(system_bp)

    return app


if __name__ == "__main__":
    from .general_inspection import start_worker

    app = create_app()
    with app.app_context():
        start_worker()

    app.run(
        host="127.0.0.1",
        port=8000,
        debug=False,
    )
