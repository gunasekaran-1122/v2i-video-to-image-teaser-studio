import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

from app.core.config import settings

password_hasher = PasswordHasher()

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
PASSWORD_SPECIAL = re.compile(r"[^A-Za-z0-9]")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return password_hasher.verify(hashed_password, password)
    except (VerifyMismatchError, VerificationError):
        return False


def password_strength_issues(password: str) -> list[str]:
    """Return human-readable reasons the password is not strong enough."""
    issues: list[str] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        issues.append(f"at least {PASSWORD_MIN_LENGTH} characters")
    if len(password) > PASSWORD_MAX_LENGTH:
        issues.append(f"no more than {PASSWORD_MAX_LENGTH} characters")
    if not any(char.islower() for char in password):
        issues.append("one lowercase letter")
    if not any(char.isupper() for char in password):
        issues.append("one uppercase letter")
    if not any(char.isdigit() for char in password):
        issues.append("one number")
    if not PASSWORD_SPECIAL.search(password):
        issues.append("one special character")
    return issues


def validate_password_strength(password: str) -> None:
    issues = password_strength_issues(password)
    if issues:
        raise ValueError("Password must contain " + ", ".join(issues))


def generate_secure_token() -> str:
    """Generate a URL-safe, high-entropy one-time token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Store only an irreversible SHA-256 hash of one-time tokens."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_refresh_token(token: str) -> str:
    return hash_token(token)


OTP_LENGTH = 6


def generate_otp(length: int = OTP_LENGTH) -> str:
    """Return a cryptographically random numeric one-time password."""
    if length < 1:
        raise ValueError("OTP length must be positive")
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def hash_otp(user_id: uuid.UUID, otp: str) -> str:
    """Keyed hash so a leaked database cannot be brute-forced offline."""
    message = f"email-verification:{user_id}:{otp}".encode("utf-8")
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()


def otp_matches(user_id: uuid.UUID, otp: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(user_id, otp), expected_hash)


def ensure_utc(value: datetime) -> datetime:
    """Normalise datetimes returned by SQLite/Postgres for safe comparison."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def create_access_token(subject: uuid.UUID) -> tuple[str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": str(subject),
        "type": "access",
        "exp": expires_at,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256"), expires_at


def create_refresh_token(subject: uuid.UUID) -> tuple[str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.refresh_token_expire_days
    )
    payload = {
        "sub": str(subject),
        "type": "refresh",
        "exp": expires_at,
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256"), expires_at


def decode_token(token: str, expected_type: str) -> dict:
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=["HS256"],
        options={"require": ["sub", "exp", "iat", "type", "jti"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload
