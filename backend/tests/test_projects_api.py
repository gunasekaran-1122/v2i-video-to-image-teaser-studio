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
from tests.support import register_verify_login


@pytest_asyncio.fixture
async def project_db():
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


async def register_and_login(client: AsyncClient, email: str) -> dict:
    return await register_verify_login(client, email, full_name="Project Owner")


@pytest.mark.asyncio
async def test_project_crud_and_user_isolation(project_db) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        owner_tokens = await register_and_login(client, "owner@example.com")
        other_tokens = await register_and_login(client, "other@example.com")

        owner_headers = {
            "Authorization": f"Bearer {owner_tokens['access_token']}"
        }
        other_headers = {
            "Authorization": f"Bearer {other_tokens['access_token']}"
        }

        created = await client.post(
            "/api/v1/projects",
            headers=owner_headers,
            json={"name": "Launch Project", "description": "First teaser"},
        )
        assert created.status_code == 201
        project = created.json()
        project_id = project["id"]
        assert project["name"] == "Launch Project"

        listed = await client.get("/api/v1/projects", headers=owner_headers)
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()] == [project_id]

        other_list = await client.get("/api/v1/projects", headers=other_headers)
        assert other_list.status_code == 200
        assert other_list.json() == []

        unauthorized_view = await client.get(
            f"/api/v1/projects/{project_id}",
            headers=other_headers,
        )
        assert unauthorized_view.status_code == 404

        unauthorized_update = await client.put(
            f"/api/v1/projects/{project_id}",
            headers=other_headers,
            json={"name": "Stolen Project"},
        )
        assert unauthorized_update.status_code == 404

        updated = await client.put(
            f"/api/v1/projects/{project_id}",
            headers=owner_headers,
            json={"name": "Updated Launch", "description": None},
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Updated Launch"
        assert updated.json()["description"] is None

        unauthorized_delete = await client.delete(
            f"/api/v1/projects/{project_id}",
            headers=other_headers,
        )
        assert unauthorized_delete.status_code == 404

        deleted = await client.delete(
            f"/api/v1/projects/{project_id}",
            headers=owner_headers,
        )
        assert deleted.status_code == 204

        missing = await client.get(
            f"/api/v1/projects/{project_id}",
            headers=owner_headers,
        )
        assert missing.status_code == 404
