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
        default="development-only-secret-key-change-me",
        min_length=32,
    )
    database_url: str = "postgresql+asyncpg://v2i:v2i_password@localhost:5432/v2i"
    storage_root: Path = Path("./storage")
    cors_origins: list[str] = ["http://localhost:5173"]
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    max_upload_size_mb: int = 500
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Public frontend URL used to build links in verification/reset emails.
    frontend_url: str = "http://localhost:5173"

    # SMTP email delivery. All values come from the environment; nothing is
    # hardcoded and credentials are never sent to the browser.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "V2I Teaser Studio"
    smtp_use_tls: bool = True

    # One-time password (OTP) lifetimes and brute-force protection.
    email_verification_otp_expire_minutes: int = 2
    email_verification_otp_max_attempts: int = 5
    email_verification_resend_cooldown_seconds: int = 60

    # Password reset tokens and resend protection.
    password_reset_expire_minutes: int = 60
    password_reset_resend_cooldown_seconds: int = 60

    # Profile photo limits.
    max_profile_photo_size_mb: int = 5

    # Admin storage controls. Capacity is the reporting budget for the whole
    # storage root; the per-user limit is the fallback when an account has no
    # custom limit. Neither value is a hardcoded statistic: totals are measured
    # from files on disk.
    storage_capacity_mb: int = 20480
    default_user_upload_limit_mb: int = 2048

    # A queued/running job older than this is considered stuck.
    stuck_job_minutes: int = 30

    # Never offer files modified within this window for orphan cleanup, so
    # in-flight uploads and generations are not deleted.
    orphan_min_age_minutes: int = 10

    # Set to true only when a trusted reverse proxy overwrites X-Forwarded-For.
    trust_proxy_headers: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
