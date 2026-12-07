import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import models  # noqa: F401
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.role import Role
from app.models.user import User
from tests.support import login, register_and_verify


@pytest_asyncio.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def override_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        yield factory
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


async def promote_to_admin(session_factory, email: str) -> None:
    async with session_factory() as session:
        role = (
            await session.execute(select(Role).where(Role.name == "admin"))
        ).scalar_one()
        user = (
            await session.execute(select(User).where(User.email == email))
        ).scalar_one()
        user.role_id = role.id
        await session.commit()


def headers(tokens: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.mark.asyncio
async def test_admin_user_management_flow(session_factory, fake_email_service) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "admin@example.com", full_name="Ada Admin")
        await register_and_verify(client, "member@example.com", full_name="Mia Member")
        await promote_to_admin(session_factory, "admin@example.com")

        admin_tokens = (await login(client, "admin@example.com")).json()
        member_tokens = (await login(client, "member@example.com")).json()
        admin_auth = headers(admin_tokens)
        member_auth = headers(member_tokens)

        forbidden = await client.get("/api/v1/admin/users", headers=member_auth)
        assert forbidden.status_code == 403

        listing = await client.get(
            "/api/v1/admin/users?search=member&status=active&page=1&page_size=10",
            headers=admin_auth,
        )
        assert listing.status_code == 200, listing.text
        body = listing.json()
        assert body["total"] == 1
        assert body["page"] == 1
        assert body["pages"] == 1
        member = body["items"][0]
        assert member["email"] == "member@example.com"
        assert member["role"]["name"] == "user"
        assert member["last_login_at"] is not None

        updated = await client.patch(
            f"/api/v1/admin/users/{member['id']}",
            headers=admin_auth,
            json={"full_name": "Mia Updated", "email": "mia@example.com"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["full_name"] == "Mia Updated"
        assert updated.json()["email"] == "mia@example.com"

        invalid = await client.patch(
            f"/api/v1/admin/users/{member['id']}",
            headers=admin_auth,
            json={"full_name": " A "},
        )
        assert invalid.status_code == 422

        duplicate = await client.patch(
            f"/api/v1/admin/users/{member['id']}",
            headers=admin_auth,
            json={"email": "admin@example.com"},
        )
        assert duplicate.status_code == 409

        deactivated = await client.patch(
            f"/api/v1/admin/users/{member['id']}/status",
            headers=admin_auth,
            json={"is_active": False},
        )
        assert deactivated.status_code == 200, deactivated.text
        assert deactivated.json()["is_active"] is False

        blocked = await client.get("/api/v1/users/me", headers=member_auth)
        assert blocked.status_code == 401
        blocked_login = await login(client, "mia@example.com")
        assert blocked_login.status_code == 403

        activated = await client.patch(
            f"/api/v1/admin/users/{member['id']}/status",
            headers=admin_auth,
            json={"is_active": True},
        )
        assert activated.status_code == 200, activated.text
        assert activated.json()["is_active"] is True
        assert (await client.get("/api/v1/users/me", headers=member_auth)).status_code == 200

        admin_id = (await client.get("/api/v1/users/me", headers=admin_auth)).json()["id"]
        self_deactivate = await client.patch(
            f"/api/v1/admin/users/{admin_id}/status",
            headers=admin_auth,
            json={"is_active": False},
        )
        assert self_deactivate.status_code == 400
        self_delete = await client.delete(
            f"/api/v1/admin/users/{admin_id}", headers=admin_auth
        )
        assert self_delete.status_code == 400

        deleted = await client.delete(
            f"/api/v1/admin/users/{member['id']}", headers=admin_auth
        )
        assert deleted.status_code == 204
        missing = await client.get(
            f"/api/v1/admin/users/{member['id']}", headers=admin_auth
        )
        assert missing.status_code == 404
        gone = await login(client, "mia@example.com")
        assert gone.status_code == 401
