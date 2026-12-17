"""CaptureMoments Flask application factory & entrypoint."""

import logging
from flask import Flask, jsonify, render_template, request

from config import Config
from routes import ALL_BLUEPRINTS
from services import (
    AIService,
    DatabaseService,
    NotificationService,
    RecommendationService,
    S3MediaService,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(config_object=Config) -> Flask:
    """Construct and configure the CaptureMoments Flask application."""
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(config_object)

    insecure_defaults = {
        "dev-capturemoments-insecure-key-change-me",
        "change-this-to-a-long-random-secret-key-in-production",
    }
    if (
        app.config.get("FLASK_ENV") == "production"
        and not app.config.get("TESTING")
        and app.config.get("SECRET_KEY") in insecure_defaults
    ):
        raise RuntimeError(
            "Refusing to start in production with an insecure default SECRET_KEY. "
            "Set a strong random SECRET_KEY in your .env file."
        )

    # Initialize core service extensions
    db = DatabaseService(
        backend=app.config["STORAGE_BACKEND"],
        local_db_path=app.config["LOCAL_DB_PATH"],
        aws_region=app.config["AWS_REGION"],
        table_names=app.config["DYNAMODB_TABLES"],
        endpoint_url=app.config.get("DYNAMODB_ENDPOINT_URL"),
    )
    media = S3MediaService(
        backend=app.config["MEDIA_BACKEND"],
        bucket_name=app.config["S3_BUCKET_NAME"],
        upload_prefix=app.config["S3_UPLOAD_PREFIX"],
        aws_region=app.config["AWS_REGION"],
        local_upload_dir=app.config["LOCAL_UPLOAD_DIR"],
        max_upload_mb=app.config["MAX_UPLOAD_MB"],
        allowed_extensions=tuple(app.config["ALLOWED_IMAGE_EXTENSIONS"]),
    )
    notifier = NotificationService(
        db=db,
        backend=app.config["NOTIFICATION_BACKEND"],
        sns_topic_arn=app.config["SNS_TOPIC_ARN"],
        aws_region=app.config["AWS_REGION"],
    )
    ai = AIService(
        provider=app.config["AI_PROVIDER"],
        model_id=app.config["AWS_BEDROCK_MODEL_ID"],
        aws_region=app.config["AWS_BEDROCK_REGION"],
    )
    recommender = RecommendationService(db=db, ai_service=ai)

    app.extensions["db"] = db
    app.extensions["media"] = media
    app.extensions["notifier"] = notifier
    app.extensions["ai"] = ai
    app.extensions["recommender"] = recommender

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    # Seed realistic demo data safely only when explicitly enabled and DB is empty
    if app.config.get("AUTO_SEED_DEMO", False):
        from seed import seed_demo_data

        seed_demo_data(app, force=False)

    # Global error handlers
    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found", "message": "Requested resource does not exist."}), 404
        return render_template("index.html"), 404

    @app.errorhandler(413)
    def handle_413(err):
        return (
            jsonify(
                {
                    "error": "File too large",
                    "message": f"Uploaded file exceeds {app.config['MAX_UPLOAD_MB']} MB limit.",
                }
            ),
            413,
        )

    @app.errorhandler(500)
    def handle_500(err):
        app.logger.exception("Unhandled server error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error", "message": "An unexpected error occurred."}), 500
        return "Internal server error", 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=app.config["PORT"], debug=app.config["DEBUG"])
