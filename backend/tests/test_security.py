from datetime import datetime
import uuid

from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_is_not_plaintext() -> None:
    password = "a-secure-test-password"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("incorrect-password", hashed)


def test_access_token_round_trip() -> None:
    user_id = uuid.uuid4()
    token, expires_at = create_access_token(user_id)
    payload = decode_token(token, "access")

    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"
    assert isinstance(expires_at, datetime)
