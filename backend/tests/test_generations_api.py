import asyncio
from datetime import date
from types import SimpleNamespace
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app import models  # noqa: F401
from app.core.config import settings
from app.core.security import decode_token
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.generation import Generation
from app.models.image import Image as GeneratedImage
from app.models.job import Job
from app.models.product import Product
from app.models.project import Project
from app.models.role import Role
from app.models.user import User
from app.models.video import Video
from app.services.storage_service import StorageService
from app.tasks import generation_tasks
from tests.support import register_verify_login


@pytest_asyncio.fixture
async def generation_db():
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


async def _register_and_login(client: AsyncClient, email: str) -> dict:
    return await register_verify_login(client, email, full_name="Teaser Owner")


@pytest.mark.asyncio
async def test_generation_api_uses_template_inputs_and_requires_ready_product(
    generation_db,
    monkeypatch,
    tmp_path,
) -> None:
    from app.api.routes import generations as generation_routes

    storage_root = tmp_path / "teaser-storage"
    monkeypatch.setattr(settings, "storage_root", storage_root)
    dispatched: list[tuple[str, ...]] = []

    def enqueue(*args: str) -> SimpleNamespace:
        dispatched.append(args)
        return SimpleNamespace(id="teaser-task-id")

    monkeypatch.setattr(generation_routes.generate_teaser, "delay", enqueue)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client, "teaser-owner@example.com")
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        project_response = await client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "Launch Project"},
        )
        assert project_response.status_code == 201
        owner_id = uuid.UUID(
            decode_token(tokens["access_token"], "access")["sub"]
        )
        project_id = uuid.UUID(project_response.json()["id"])
        video_id = uuid.uuid4()
        product_key = f"products/{owner_id}/{video_id}.png"
        product_path = StorageService(root=storage_root).resolve(product_key)
        product_path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (30, 50), (220, 80, 40, 255)).save(product_path)

        async with generation_db() as db:
            db.add(
                Video(
                    id=video_id,
                    owner_id=owner_id,
                    project_id=project_id,
                    original_name="product.mp4",
                    storage_key=f"videos/{owner_id}/product.mp4",
                    mime_type="video/mp4",
                    size_bytes=1,
                    status="completed",
                )
            )
            db.add(
                Product(
                    video_id=video_id,
                    owner_id=owner_id,
                    storage_key=product_key,
                    mime_type="image/png",
                    width=30,
                    height=50,
                    confidence=0.9,
                    isolation_method="birefnet",
                )
            )
            await db.commit()

        payload = {
            "primary_color": "#153a62",
            "secondary_color": "#a9d6e5",
            "launch_date": "2027-01-15",
            "contact_email": "launch@example.com",
            "mobile_number": "+91 98765 43210",
        }
        created = await client.post(
            f"/api/v1/videos/{video_id}/generations",
            headers=headers,
            json=payload,
        )
        assert created.status_code == 201
        generation = created.json()
        assert generation["status"] == "queued"
        assert generation["primary_color"] == "#153A62"
        assert generation["secondary_color"] == "#A9D6E5"
        assert generation["launch_date"] == "2027-01-15"
        assert generation["contact_email"] == "launch@example.com"
        assert generation["mobile_number"] == "+91 98765 43210"
        assert generation["metadata_json"]["headline"] == "Something New Is Coming"
        assert "price_inr" not in generation
        assert "aspect_ratio" not in generation
        assert len(dispatched) == 1

        unavailable_video_id = uuid.uuid4()
        async with generation_db() as db:
            db.add(
                Video(
                    id=unavailable_video_id,
                    owner_id=owner_id,
                    project_id=project_id,
                    original_name="processing.mp4",
                    storage_key=f"videos/{owner_id}/processing.mp4",
                    mime_type="video/mp4",
                    size_bytes=1,
                    status="processing",
                )
            )
            await db.commit()
        unavailable = await client.post(
            f"/api/v1/videos/{unavailable_video_id}/generations",
            headers=headers,
            json=payload,
        )
        assert unavailable.status_code == 409
        assert len(dispatched) == 1


def test_teaser_task_renders_fixed_template_without_cloudflare(
    tmp_path,
    monkeypatch,
) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'teaser-task.db'}"
    )
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    storage_root = tmp_path / "private"
    monkeypatch.setattr(settings, "storage_root", storage_root)
    storage = StorageService(root=storage_root)

    owner_id = uuid.uuid4()
    project_id = uuid.uuid4()
    video_id = uuid.uuid4()
    generation_id = uuid.uuid4()
    job_id = uuid.uuid4()
    product_key = f"products/{owner_id}/{video_id}.png"
    product_path = storage.resolve(product_key)
    product_path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (80, 120), (220, 80, 40, 255)).save(product_path)

    async def prepare_database() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with session_factory() as db:
            role = Role(name="user")
            db.add(role)
            await db.flush()
            db.add(
                User(
                    id=owner_id,
                    role_id=role.id,
                    email="teaser-task@example.com",
                    full_name="Teaser Task",
                    hashed_password="unused",
                )
            )
            db.add(Project(id=project_id, owner_id=owner_id, name="Teaser"))
            db.add(
                Video(
                    id=video_id,
                    owner_id=owner_id,
                    project_id=project_id,
                    original_name="product.mp4",
                    storage_key=f"videos/{owner_id}/product.mp4",
                    mime_type="video/mp4",
                    size_bytes=1,
                    status="completed",
                )
            )
            db.add(
                Product(
                    video_id=video_id,
                    owner_id=owner_id,
                    storage_key=product_key,
                    mime_type="image/png",
                    width=80,
                    height=120,
                    confidence=0.9,
                    isolation_method="birefnet",
                )
            )
            db.add(
                Generation(
                    id=generation_id,
                    video_id=video_id,
                    owner_id=owner_id,
                    generation_type="teaser",
                    prompt=None,
                    model_name="pillow-template-v1",
                    primary_color="#153A62",
                    secondary_color="#A9D6E5",
                    launch_date=date(2027, 1, 15),
                    contact_email="launch@example.com",
                    mobile_number="+91 98765 43210",
                    status="queued",
                    progress_percentage=0,
                    metadata_json={"stage": "queued"},
                )
            )
            db.add(
                Job(
                    id=job_id,
                    owner_id=owner_id,
                    task_type="teaser_generation",
                    status="queued",
                    progress_percentage=0,
                    resource_type="generation",
                    resource_id=generation_id,
                )
            )
            await db.commit()

    monkeypatch.setattr(generation_tasks, "AsyncSessionLocal", session_factory)
    asyncio.run(prepare_database())
    generation_tasks.generate_teaser.run(
        str(generation_id),
        str(owner_id),
        str(job_id),
    )

    async def verify_results() -> None:
        async with session_factory() as db:
            generation = await db.get(Generation, generation_id)
            job = await db.get(Job, job_id)
            images = await db.execute(
                select(GeneratedImage).where(
                    GeneratedImage.generation_id == generation_id
                )
            )
            generated_images = list(images.scalars().all())
            assert generation is not None
            assert generation.status == "completed"
            assert generation.progress_percentage == 100
            assert generation.metadata_json["stage"] == "completed"
            assert job is not None
            assert job.status == "completed"
            assert len(generated_images) == 1
            assert generated_images[0].mime_type == "image/png"
            assert (
                generated_images[0].width,
                generated_images[0].height,
            ) == (1080, 1350)
            assert (storage_root / generated_images[0].storage_key).is_file()

    asyncio.run(verify_results())
    asyncio.run(engine.dispose())
