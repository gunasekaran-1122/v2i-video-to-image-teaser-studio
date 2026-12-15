import uuid
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import models  # noqa: F401
from app.core.config import settings
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.frame import Frame
from app.models.generation import Generation
from app.models.image import Image
from app.models.product import Product
from app.models.video import Video
from tests.support import register_verify_login


@pytest_asyncio.fixture
async def cleanup_db():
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
        app.dependency_overrides.pop(get_db, None)
        await engine.dispose()


def write_file(root: Path, key: str) -> Path:
    path = root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"test")
    return path


async def seed_video(
    session_factory,
    owner_id,
    project_id,
    *,
    video_key: str,
    frame_key: str,
    product_key: str,
    image_key: str,
) -> tuple[Video, Generation, Image]:
    async with session_factory() as session:
        video = Video(
            owner_id=owner_id,
            project_id=project_id,
            original_name="demo.mp4",
            storage_key=video_key,
            mime_type="video/mp4",
            size_bytes=4,
            status="completed",
            progress_percentage=100,
        )
        session.add(video)
        await session.flush()

        session.add(
            Frame(
                video_id=video.id,
                owner_id=owner_id,
                storage_key=frame_key,
                frame_index=0,
                timestamp_seconds=0,
            )
        )
        session.add(
            Product(
                video_id=video.id,
                owner_id=owner_id,
                storage_key=product_key,
                isolation_method="test",
            )
        )
        generation = Generation(
            video_id=video.id,
            owner_id=owner_id,
            model_name="pillow-template-v1",
            status="completed",
            progress_percentage=100,
        )
        session.add(generation)
        await session.flush()

        image = Image(
            generation_id=generation.id,
            owner_id=owner_id,
            image_type="teaser",
            storage_key=image_key,
            mime_type="image/png",
        )
        session.add(image)
        await session.commit()
        return video, generation, image


@pytest.mark.asyncio
async def test_deleting_a_video_removes_its_files(
    cleanup_db,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    root = tmp_path
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await register_verify_login(client, "cleanup-video@example.com")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        project = (
            await client.post(
                "/api/v1/projects",
                headers=headers,
                json={"name": "Cleanup"},
            )
        ).json()
        profile = (await client.get("/api/v1/users/me", headers=headers)).json()
        owner_id = uuid.UUID(profile["id"])

        keys = {
            "video": f"videos/{owner_id}/demo.mp4",
            "frame": f"frames/{owner_id}/video/0.jpg",
            "product": f"products/{owner_id}/video.png",
            "image": f"images/{owner_id}/teaser.png",
        }
        for key in keys.values():
            write_file(root, key)

        video, _generation, _image = await seed_video(
            cleanup_db,
            owner_id,
            uuid.UUID(project["id"]),
            video_key=keys["video"],
            frame_key=keys["frame"],
            product_key=keys["product"],
            image_key=keys["image"],
        )

        response = await client.delete(
            f"/api/v1/videos/{video.id}",
            headers=headers,
        )
        assert response.status_code == 204

    for key in keys.values():
        assert not (root / key).exists(), f"{key} should be deleted"

    async with cleanup_db() as session:
        for model in (Video, Frame, Product, Generation, Image):
            count = (
                await session.execute(select(func.count()).select_from(model))
            ).scalar_one()
            assert count == 0, f"{model.__name__} rows should be deleted"


@pytest.mark.asyncio
async def test_video_file_endpoint_serves_the_uploaded_file(
    cleanup_db,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await register_verify_login(client, "video-file@example.com")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        project = (
            await client.post(
                "/api/v1/projects",
                headers=headers,
                json={"name": "Player"},
            )
        ).json()
        profile = (await client.get("/api/v1/users/me", headers=headers)).json()
        owner_id = uuid.UUID(profile["id"])

        stored_key = f"videos/{owner_id}/demo.mp4"
        write_file(tmp_path, stored_key)

        async with cleanup_db() as session:
            video = Video(
                owner_id=owner_id,
                project_id=uuid.UUID(project["id"]),
                original_name="demo.mp4",
                storage_key=stored_key,
                mime_type="video/mp4",
                size_bytes=4,
                status="completed",
                progress_percentage=100,
            )
            missing = Video(
                owner_id=owner_id,
                project_id=uuid.UUID(project["id"]),
                original_name="missing.mp4",
                storage_key=f"videos/{owner_id}/missing.mp4",
                mime_type="video/mp4",
                size_bytes=4,
                status="completed",
                progress_percentage=100,
            )
            session.add_all([video, missing])
            await session.commit()
            await session.refresh(video)
            await session.refresh(missing)
            video_id = video.id
            missing_id = missing.id

        response = await client.get(f"/api/v1/videos/{video_id}/file", headers=headers)
        assert response.status_code == 200
        assert response.content == b"test"
        assert response.headers["content-type"].startswith("video/mp4")

        response = await client.get(
            f"/api/v1/videos/{missing_id}/file",
            headers=headers,
        )
        assert response.status_code == 404

        # Another user cannot stream someone else's upload.
        other_tokens = await register_verify_login(client, "video-file-other@example.com")
        response = await client.get(
            f"/api/v1/videos/{video_id}/file",
            headers={"Authorization": f"Bearer {other_tokens['access_token']}"},
        )
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_deleting_a_project_removes_descendant_files(
    cleanup_db,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await register_verify_login(client, "cleanup-project@example.com")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        project = (
            await client.post(
                "/api/v1/projects",
                headers=headers,
                json={"name": "Whole project"},
            )
        ).json()
        profile = (await client.get("/api/v1/users/me", headers=headers)).json()
        owner_id = uuid.UUID(profile["id"])

        keys = {
            "video": f"videos/{owner_id}/demo.mp4",
            "frame": f"frames/{owner_id}/video/0.jpg",
            "product": f"products/{owner_id}/video.png",
            "image": f"images/{owner_id}/teaser.png",
        }
        for key in keys.values():
            write_file(tmp_path, key)

        await seed_video(
            cleanup_db,
            owner_id,
            uuid.UUID(project["id"]),
            video_key=keys["video"],
            frame_key=keys["frame"],
            product_key=keys["product"],
            image_key=keys["image"],
        )

        response = await client.delete(
            f"/api/v1/projects/{project['id']}",
            headers=headers,
        )
        assert response.status_code == 204

    for key in keys.values():
        assert not (tmp_path / key).exists(), f"{key} should be deleted"

    async with cleanup_db() as session:
        for model in (Video, Frame, Product, Generation, Image):
            count = (
                await session.execute(select(func.count()).select_from(model))
            ).scalar_one()
            assert count == 0, f"{model.__name__} rows should be deleted"


@pytest.mark.asyncio
async def test_deleting_one_generation_keeps_other_teasers(
    cleanup_db,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await register_verify_login(client, "cleanup-teaser@example.com")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        project = (
            await client.post(
                "/api/v1/projects",
                headers=headers,
                json={"name": "Teasers"},
            )
        ).json()
        profile = (await client.get("/api/v1/users/me", headers=headers)).json()
        owner_id = uuid.UUID(profile["id"])

        first_key = f"images/{owner_id}/first.png"
        second_key = f"images/{owner_id}/second.png"
        write_file(tmp_path, first_key)
        write_file(tmp_path, second_key)

        video, first_generation, _image = await seed_video(
            cleanup_db,
            owner_id,
            uuid.UUID(project["id"]),
            video_key=f"videos/{owner_id}/demo.mp4",
            frame_key=f"frames/{owner_id}/video/0.jpg",
            product_key=f"products/{owner_id}/video.png",
            image_key=first_key,
        )

        async with cleanup_db() as session:
            second = Generation(
                video_id=video.id,
                owner_id=owner_id,
                model_name="pillow-template-v1",
                status="completed",
                progress_percentage=100,
            )
            session.add(second)
            await session.flush()
            session.add(
                Image(
                    generation_id=second.id,
                    owner_id=owner_id,
                    image_type="teaser",
                    storage_key=second_key,
                    mime_type="image/png",
                )
            )
            await session.commit()
            second_id = second.id

        response = await client.delete(
            f"/api/v1/generations/{first_generation.id}",
            headers=headers,
        )
        assert response.status_code == 204

        response = await client.get(
            f"/api/v1/generations/{second_id}",
            headers=headers,
        )
        assert response.status_code == 200

    assert not (tmp_path / first_key).exists()
    assert (tmp_path / second_key).exists()
