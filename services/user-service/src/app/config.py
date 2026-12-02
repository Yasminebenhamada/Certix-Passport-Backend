import os
from pathlib import Path

from dotenv import load_dotenv
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env", override=False)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PORT = int(os.getenv("PORT", "5000"))
    PROFILE_PHOTO_STORAGE_DIR = Path(
        os.getenv("PROFILE_PHOTO_STORAGE_DIR", str(BASE_DIR / "storage" / "profile-photos"))
    )
    PROFILE_PHOTO_MAX_BYTES = int(
        os.getenv("PROFILE_PHOTO_MAX_BYTES", str(5 * 1024 * 1024))
    )
    MAX_CONTENT_LENGTH = PROFILE_PHOTO_MAX_BYTES + 1024 * 1024
    PROFILE_PHOTO_MAX_WIDTH = int(os.getenv("PROFILE_PHOTO_MAX_WIDTH", "2048"))
    PROFILE_PHOTO_MAX_HEIGHT = int(os.getenv("PROFILE_PHOTO_MAX_HEIGHT", "2048"))
    PROFILE_PHOTO_ALLOWED_FORMATS = frozenset(
        format_name.strip().upper()
        for format_name in os.getenv(
            "PROFILE_PHOTO_ALLOWED_FORMATS", "JPEG,PNG,WEBP"
        ).split(",")
        if format_name.strip()
    )

    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    GATEWAY_SHARED_SECRET = os.getenv("GATEWAY_SHARED_SECRET")

    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "15"))
    )

    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "30"))
    )

    APP_BASE_URL = os.getenv(
        "APP_BASE_URL",
        "http://localhost:8080/api/users",
    ).rstrip("/")
    FRONTEND_BASE_URL = os.getenv(
        "FRONTEND_BASE_URL",
        "http://localhost:3000",
    ).rstrip("/")
    EMAIL_CONFIRMATION_EXPIRES_MINUTES = int(
        os.getenv("EMAIL_CONFIRMATION_EXPIRES_MINUTES", "1440")
    )
    PASSWORD_RESET_EXPIRES_MINUTES = int(
        os.getenv("PASSWORD_RESET_EXPIRES_MINUTES", "60")
    )

    SMTP_HOST = os.getenv("SMTP_HOST")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
    SMTP_FROM_ADDRESS = os.getenv("SMTP_FROM_ADDRESS")
    SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "Certix Passport")
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in {
        "1",
        "true",
        "yes",
    }
    SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    SMTP_TIMEOUT_SECONDS = int(os.getenv("SMTP_TIMEOUT_SECONDS", "10"))
