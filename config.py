"""Application configuration for CaptureMoments."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration loaded from environment variables."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-capturemoments-insecure-key-change-me")
    FLASK_ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() in ("1", "true", "yes")
    PORT = int(os.environ.get("PORT", "5000"))

    # Persistence backend: "local" | "dynamodb" | "memory"
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").lower()
    LOCAL_DB_PATH = str(
        Path(os.environ.get("LOCAL_DB_PATH", str(BASE_DIR / "data" / "local_db.json")))
    )
    AUTO_SEED_DEMO = os.environ.get("AUTO_SEED_DEMO", "true").lower() in ("1", "true", "yes")

    # AWS Configuration (uses IAM Role when access keys are omitted on EC2)
    AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
    DYNAMODB_ENDPOINT_URL = os.environ.get("DYNAMODB_ENDPOINT_URL") or None

    # DynamoDB Tables
    DYNAMODB_TABLES = {
        "users": os.environ.get("DYNAMODB_TABLE_USERS", "CaptureMoments_Users"),
        "photographers": os.environ.get(
            "DYNAMODB_TABLE_PHOTOGRAPHERS", "CaptureMoments_Photographers"
        ),
        "services": os.environ.get("DYNAMODB_TABLE_SERVICES", "CaptureMoments_Services"),
        "availability": os.environ.get(
            "DYNAMODB_TABLE_AVAILABILITY", "CaptureMoments_Availability"
        ),
        "bookings": os.environ.get("DYNAMODB_TABLE_BOOKINGS", "CaptureMoments_Bookings"),
        "reviews": os.environ.get("DYNAMODB_TABLE_REVIEWS", "CaptureMoments_Reviews"),
        "notifications": os.environ.get(
            "DYNAMODB_TABLE_NOTIFICATIONS", "CaptureMoments_Notifications"
        ),
        "settings": os.environ.get("DYNAMODB_TABLE_SETTINGS", "CaptureMoments_Settings"),
    }

    # S3 Media Storage
    MEDIA_BACKEND = os.environ.get("MEDIA_BACKEND", "local").lower()
    S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "capturemoments-media-bucket")
    S3_UPLOAD_PREFIX = os.environ.get("S3_UPLOAD_PREFIX", "uploads/")
    LOCAL_UPLOAD_DIR = str(BASE_DIR / "static" / "uploads")
    MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "svg"}

    # SNS Notifications
    NOTIFICATION_BACKEND = os.environ.get("NOTIFICATION_BACKEND", "local").lower()
    SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")

    # AI Configuration
    AI_PROVIDER = os.environ.get("AI_PROVIDER", "local").lower()
    AWS_BEDROCK_MODEL_ID = os.environ.get(
        "AWS_BEDROCK_MODEL_ID", "anthropic.claude-3-haiku-20240307-v1:0"
    )
    AWS_BEDROCK_REGION = os.environ.get("AWS_BEDROCK_REGION", AWS_REGION)

    # Auth / Token settings
    TOKEN_EXPIRY_SECONDS = int(os.environ.get("TOKEN_EXPIRY_SECONDS", "86400"))  # 24h
    DEFAULT_ADMIN_EMAIL = os.environ.get("DEFAULT_ADMIN_EMAIL", "admin@capturemoments.ai")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("DEFAULT_ADMIN_PASSWORD", "Admin@Capture2026!")

    # Session cookie security (set SESSION_COOKIE_SECURE=true behind HTTPS/ALB)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "false").lower() in ("1", "true", "yes")
    )


class TestingConfig(Config):
    """Isolated configuration for automated test runs."""

    TESTING = True
    DEBUG = False
    STORAGE_BACKEND = "memory"
    MEDIA_BACKEND = "local"
    NOTIFICATION_BACKEND = "local"
    AI_PROVIDER = "local"
    AUTO_SEED_DEMO = False
    SECRET_KEY = "test-secret-key-capturemoments"
