
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Video to Product Launch Teaser Generator"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    secret_key: str = Field(
        default="development-only-secret-key",
        min_length=32,
    )

    database_url: str = (
        "postgresql+asyncpg://v2i:v2i_password@localhost:5432/v2i"
    )

    storage_root: Path = Path("./storage")
    cors_origins: list[str] = ["http://localhost:3000"]

    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    max_upload_size_mb: int = 500

    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Public frontend URL used in verification and reset emails.
    frontend_url: str = "http://localhost:5173"

    # Resend email API configuration.
    resend_api_key: str | None = None
    resend_from_email: str | None = None
    resend_from_name: str = "V2I Teaser Studio"

    # One-time password (OTP) lifetimes and brute-force protection.
    email_verification_otp_expire_minutes: int = 2
    email_verification_otp_max_attempts: int = 5
    email_verification_resend_cooldown_seconds: int = 60

    # Password reset tokens and resend protection.
    password_reset_expire_minutes: int = 60
    password_reset_resend_cooldown_seconds: int = 60

    # Profile photo limits.
    max_profile_photo_size_mb: int = 5

    # Admin storage controls.
    storage_capacity_mb: int = 20480
    default_user_upload_limit_mb: int = 2048

    # Queued/running job timeout.
    stuck_job_minutes: int = 30

    # Orphan file cleanup protection.
    orphan_min_age_minutes: int = 10

    # Enable only behind a trusted reverse proxy.
    trust_proxy_headers: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
