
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


def create_app():

    app = Flask(__name__)

    app.config.from_object(Config)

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

    folders = [
        ROOT / "instance",
        Config.UPLOAD_FOLDER,
        Config.HEATMAP_FOLDER,
        Config.MODEL_FOLDER,
        Config.EVALUATION_FOLDER,
    ]

    for folder in folders:
        Path(folder).mkdir(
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
            db.session.execute(text("SELECT 1"))
            database_status = "connected"

        except Exception:
            db.session.rollback()
            database_status = "unavailable"

        model_exists = (
            Config.MODEL_FOLDER
            / "patchcore_bottle_v1.pt"
        ).is_file()

        calibration_exists = (
            Config.MODEL_FOLDER
            / "threshold.json"
        ).is_file()

        evaluation_exists = (
            Config.EVALUATION_FOLDER
            / "metrics.json"
        ).is_file()

        return jsonify({
            "status": (
                "healthy"
                if database_status == "connected"
                else "degraded"
            ),
            "database": database_status,
            "model_file_exists": model_exists,
            "calibration_file_exists": calibration_exists,
            "evaluation_file_exists": evaluation_exists,
        }), (
            200
            if database_status == "connected"
            else 503
        )

    @app.errorhandler(413)
    def file_too_large(error):
        return jsonify({
            "error": "File exceeds the 10 MB limit"
        }), 413

    from .routes.suppliers import suppliers_bp
    from .routes.batches import batches_bp

    app.register_blueprint(suppliers_bp)
    app.register_blueprint(batches_bp)

    return app


if __name__ == "__main__":

    app = create_app()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
    )
