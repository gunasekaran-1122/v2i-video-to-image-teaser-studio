import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app import models  # noqa: F401
from app.models.pending_registration import PendingRegistration
from app.models.user import User
from tests.support import STRONG_PASSWORD, login


@pytest_asyncio.fixture
async def db_session():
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
        yield session_factory
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


@pytest.mark.asyncio
async def test_register_verify_login_refresh_profile_logout(db_session, fake_email_service) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        register = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "owner@example.com",
                "full_name": "Test Owner",
                "password": STRONG_PASSWORD,
            },
        )
        assert register.status_code == 201
        body = register.json()
        assert body["email"] == "owner@example.com"
        assert body["verification_email_sent"] is True

        # Registration is staged only: the user account does not exist yet.
        async with db_session() as db:
            assert (await db.execute(select(User))).scalars().all() == []
            pending = (await db.execute(select(PendingRegistration))).scalar_one()
            assert pending.email == "owner@example.com"

        blocked = await login(client, "owner@example.com")
        assert blocked.status_code == 403
        assert blocked.json()["code"] == "email_not_verified"
        assert "verify your email" in blocked.json()["detail"].lower()

        code = fake_email_service.verification_code("owner@example.com")
        verified = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "owner@example.com", "code": code},
        )
        assert verified.status_code == 200
        assert verified.json()["email"] == "owner@example.com"
        assert verified.json()["already_verified"] is False

        async with db_session() as db:
            user = (await db.execute(select(User))).scalar_one()
            assert user.email == "owner@example.com"
            assert user.is_email_verified is True
            assert (
                await db.execute(select(PendingRegistration))
            ).scalars().all() == []

        reused = await client.post(
            "/api/v1/auth/verify-otp",
            json={"email": "owner@example.com", "code": code},
        )
        assert reused.status_code == 200
        assert reused.json()["email"] == "owner@example.com"
        assert reused.json()["already_verified"] is True

        login_response = await login(client, "owner@example.com")
        assert login_response.status_code == 200
        login_tokens = login_response.json()

        me = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {login_tokens['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["full_name"] == "Test Owner"
        assert me.json()["is_email_verified"] is True

        refreshed = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_tokens["refresh_token"]},
        )
        assert refreshed.status_code == 200
        refreshed_tokens = refreshed.json()

        reused_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_tokens["refresh_token"]},
        )
        assert reused_refresh.status_code == 401

        logout = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": refreshed_tokens["refresh_token"]},
        )
        assert logout.status_code == 204

        after_logout = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refreshed_tokens["refresh_token"]},
        )
        assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_weak_password_is_rejected(db_session) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "weak@example.com",
                "full_name": "Weak Password",
                "password": "alllowercase",
            },
        )
        assert response.status_code == 422
        assert "uppercase" in str(response.json()["detail"]).lower()
