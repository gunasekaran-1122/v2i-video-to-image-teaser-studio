import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import models  # noqa: F401
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from tests.support import ALT_PASSWORD, STRONG_PASSWORD, login, register, verify_otp


@pytest_asyncio.fixture
async def otp_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        yield
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_password_reset_otp_end_to_end(
    otp_db, fake_email_service
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        email = "reset@example.com"
        await register(client, email, password=STRONG_PASSWORD)
        # Verify the account so we can log in with the new password later.
        await verify_otp(client, email)

        requested = await client.post(
            "/api/v1/auth/forgot-password", json={"email": email}
        )
        assert requested.status_code == 200

        code = fake_email_service.verification_code(email)

        # A wrong code is rejected but does not consume the valid one.
        wrong = await client.post(
            "/api/v1/auth/verify-password-reset-otp",
            json={"email": email, "code": "000000" if code != "000000" else "111111"},
        )
        assert wrong.status_code == 200
        assert wrong.json()["already_verified"] is False

        # The correct code verifies without being consumed.
        verified = await client.post(
            "/api/v1/auth/verify-password-reset-otp",
            json={"email": email, "code": code},
        )
        assert verified.status_code == 200
        assert verified.json()["already_verified"] is True

        verified_again = await client.post(
            "/api/v1/auth/verify-password-reset-otp",
            json={"email": email, "code": code},
        )
        assert verified_again.status_code == 200
        assert verified_again.json()["already_verified"] is True

        reset = await client.post(
            "/api/v1/auth/reset-password-by-otp",
            json={"email": email, "code": code, "new_password": ALT_PASSWORD},
        )
        assert reset.status_code == 200

        # The code is single-use once the password has actually changed.
        reused = await client.post(
            "/api/v1/auth/reset-password-by-otp",
            json={"email": email, "code": code, "new_password": ALT_PASSWORD},
        )
        assert reused.status_code == 400
        assert reused.json()["code"] == "invalid_verification_code"

        # The new password works and the old one no longer does.
        assert (await login(client, email, ALT_PASSWORD)).status_code == 200
        assert (await login(client, email, STRONG_PASSWORD)).status_code == 401


@pytest.mark.asyncio
async def test_password_reset_otp_requires_valid_code(
    otp_db, fake_email_service
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        email = "nocode@example.com"
        await register(client, email, password=STRONG_PASSWORD)
        await verify_otp(client, email)

        await client.post("/api/v1/auth/forgot-password", json={"email": email})

        missing = await client.post(
            "/api/v1/auth/reset-password-by-otp",
            json={"email": email, "new_password": ALT_PASSWORD},
        )
        assert missing.status_code == 400
        assert missing.json()["code"] == "missing_fields"

        invalid = await client.post(
            "/api/v1/auth/reset-password-by-otp",
            json={"email": email, "code": "000000", "new_password": ALT_PASSWORD},
        )
        assert invalid.status_code == 400
        assert invalid.json()["code"] == "invalid_verification_code"
