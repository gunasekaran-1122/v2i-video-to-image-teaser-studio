import io
import os
import time
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from starlette.datastructures import Headers, UploadFile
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
from app.models.generation import Generation
from app.models.image import Image
from app.models.job import Job
from app.models.project import Project
from app.models.role import Role
from app.models.user import User
from app.models.video import Video
from app.services import admin_job_service as admin_job_module
from app.services import video_service
from app.services.admin_job_service import AdminJobService
from app.services.video_service import UploadLimitExceededError, VideoService
from tests.support import (
    STRONG_PASSWORD,
    login,
    register_and_verify,
)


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


async def user_id_for(session_factory, email: str):
    async with session_factory() as session:
        return (
            await session.execute(select(User.id).where(User.email == email))
        ).scalar_one()


@pytest.mark.asyncio
async def test_storage_admin_flow(
    session_factory,
    fake_email_service,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "storage_root", tmp_path)
    monkeypatch.setattr(settings, "storage_capacity_mb", 100)
    monkeypatch.setattr(settings, "default_user_upload_limit_mb", 10)
    monkeypatch.setattr(settings, "orphan_min_age_minutes", 0)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "admin@example.com", full_name="Ada Admin")
        await register_and_verify(client, "member@example.com", full_name="Mia Member")
        await promote_to_admin(session_factory, "admin@example.com")

        admin_auth = headers((await login(client, "admin@example.com")).json())
        member_auth = headers((await login(client, "member@example.com")).json())
        member_id = await user_id_for(session_factory, "member@example.com")

        avatar_key = f"avatars/{member_id}/photo.jpg"
        avatar_path = tmp_path / avatar_key
        avatar_path.parent.mkdir(parents=True, exist_ok=True)
        avatar_path.write_bytes(b"avatar")

        orphan_key = f"videos/{member_id}/orphan.mp4"
        orphan_path = tmp_path / orphan_key
        orphan_path.parent.mkdir(parents=True, exist_ok=True)
        orphan_path.write_bytes(b"x" * 100)
        old = time.time() - 120
        os.utime(orphan_path, (old, old))

        async with session_factory() as session:
            member = await session.get(User, member_id)
            member.profile_photo = avatar_key
            await session.commit()

        for path in (
            "/api/v1/admin/storage",
            "/api/v1/admin/jobs",
            "/api/v1/admin/analytics",
            "/api/v1/admin/audit-logs",
        ):
            assert (await client.get(path, headers=member_auth)).status_code == 403

        overview = await client.get(
            "/api/v1/admin/storage?search=member", headers=admin_auth
        )
        assert overview.status_code == 200, overview.text
        body = overview.json()
        assert body["total"] == 1
        item = body["items"][0]
        assert item["used_bytes"] == 106
        assert item["upload_limit_mb"] == 10
        assert item["custom_limit"] is False
        assert body["summary"]["orphan_count"] == 1
        assert body["summary"]["orphan_bytes"] == 100
        assert body["summary"]["used_bytes"] == 106

        limited = await client.patch(
            f"/api/v1/admin/storage/users/{member_id}",
            headers=admin_auth,
            json={"upload_limit_mb": 1},
        )
        assert limited.status_code == 200, limited.text
        assert limited.json()["upload_limit_mb"] == 1

        orphans = await client.get("/api/v1/admin/storage/orphans", headers=admin_auth)
        assert orphans.status_code == 200, orphans.text
        orphan_body = orphans.json()
        assert orphan_body["total"] == 1
        assert orphan_body["items"][0]["key"] == orphan_key

        cleanup = await client.post(
            "/api/v1/admin/storage/orphans/cleanup",
            headers=admin_auth,
            json={"keys": [orphan_key]},
        )
        assert cleanup.status_code == 200, cleanup.text
        assert cleanup.json()["deleted_count"] == 1
        assert cleanup.json()["deleted_bytes"] == 100
        assert not orphan_path.exists()
        assert avatar_path.exists()

        # Per-user limit is enforced before the video is stored.
        big_path = tmp_path / f"videos/{member_id}/large.bin"
        big_path.write_bytes(b"z" * (2 * 1024 * 1024))
        async with session_factory() as session:
            project = Project(owner_id=member_id, name="Limit test")
            session.add(project)
            await session.commit()
            project_id = project.id
            upload = UploadFile(
                file=io.BytesIO(b"new-video"),
                filename="clip.mp4",
                headers=Headers({"content-type": "video/mp4"}),
            )
            monkeypatch.setattr(
                video_service, "validate_video_upload", lambda *args: None
            )
            with pytest.raises(UploadLimitExceededError):
                await VideoService(session).upload(member_id, project_id, upload)

        audit = await client.get(
            "/api/v1/admin/audit-logs?limit=10", headers=admin_auth
        )
        assert audit.status_code == 200, audit.text
        actions = {entry["action"] for entry in audit.json()}
        assert {"storage.limit", "storage.orphans_cleanup"} <= actions


@pytest.mark.asyncio
async def test_job_monitoring_admin_flow(
    session_factory,
    fake_email_service,
    monkeypatch,
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "admin@example.com", full_name="Ada Admin")
        await register_and_verify(client, "member@example.com", full_name="Mia Member")
        await promote_to_admin(session_factory, "admin@example.com")
        admin_auth = headers((await login(client, "admin@example.com")).json())
        member_auth = headers((await login(client, "member@example.com")).json())
        member_id = await user_id_for(session_factory, "member@example.com")

        now = datetime.now(timezone.utc)
        async with session_factory() as session:
            project = Project(owner_id=member_id, name="Monitoring")
            session.add(project)
            await session.flush()
            video = Video(
                owner_id=member_id,
                project_id=project.id,
                original_name="launch.mp4",
                storage_key=f"videos/{member_id}/launch.mp4",
                mime_type="video/mp4",
                size_bytes=2048,
                status="failed",
                progress_percentage=100,
                error_message="processing failed",
            )
            session.add(video)
            await session.flush()
            generation = Generation(
                video_id=video.id,
                owner_id=member_id,
                model_name="pillow-template-v1",
                generation_type="teaser",
                launch_date=date(2027, 1, 15),
                status="failed",
                progress_percentage=100,
                error_message="teaser failed",
            )
            session.add(generation)
            await session.flush()
            failed_job = Job(
                owner_id=member_id,
                task_type="teaser_generation",
                status="failed",
                progress_percentage=100,
                resource_type="generation",
                resource_id=generation.id,
                error_message="teaser failed",
                started_at=now - timedelta(seconds=90),
                completed_at=now - timedelta(seconds=30),
            )
            queued_job = Job(
                owner_id=member_id,
                task_type="video_processing",
                status="queued",
                progress_percentage=0,
                resource_type="video",
                resource_id=video.id,
                created_at=now - timedelta(hours=2),
            )
            running_job = Job(
                owner_id=member_id,
                task_type="video_processing",
                status="running",
                progress_percentage=40,
                resource_type="video",
                resource_id=video.id,
                started_at=now - timedelta(hours=2),
            )
            fresh_job = Job(
                owner_id=member_id,
                task_type="video_processing",
                status="queued",
                progress_percentage=0,
                resource_type="video",
                resource_id=video.id,
            )
            session.add_all([failed_job, queued_job, running_job, fresh_job])
            await session.commit()
            failed_id = failed_job.id
            queued_id = queued_job.id
            running_id = running_job.id
            fresh_id = fresh_job.id

        async def no_revoke(self, task_id, terminate):
            return None

        monkeypatch.setattr(AdminJobService, "_revoke_task", no_revoke)
        from app.tasks import generation_tasks

        monkeypatch.setattr(
            generation_tasks.generate_teaser,
            "delay",
            lambda *args, **kwargs: SimpleNamespace(id="retry-task-1"),
        )
        monkeypatch.setattr(
            admin_job_module,
            "celery_app",
            SimpleNamespace(control=SimpleNamespace(revoke=lambda *a, **k: None)),
        )

        assert (await client.get("/api/v1/admin/jobs", headers=member_auth)).status_code == 403

        listing = await client.get(
            "/api/v1/admin/jobs?page=1&page_size=10", headers=admin_auth
        )
        assert listing.status_code == 200, listing.text
        body = listing.json()
        assert body["total"] == 4
        assert body["counts"]["failed"] == 1
        assert body["counts"]["queued"] == 2
        assert body["counts"]["running"] == 1
        assert body["stuck_count"] == 2  # queued and running jobs older than 30 minutes
        by_id = {item["id"]: item for item in body["items"]}
        assert by_id[str(failed_id)]["duration_seconds"] == 60
        assert by_id[str(failed_id)]["is_stuck"] is False
        assert by_id[str(queued_id)]["is_stuck"] is True
        assert by_id[str(fresh_id)]["is_stuck"] is False

        detail = await client.get(
            f"/api/v1/admin/jobs/{failed_id}", headers=admin_auth
        )
        assert detail.status_code == 200, detail.text
        assert detail.json()["resource_details"]["kind"] == "generation"
        assert detail.json()["owner_name"] == "Mia Member"

        retried = await client.post(
            f"/api/v1/admin/jobs/{failed_id}/retry", headers=admin_auth
        )
        assert retried.status_code == 200, retried.text
        retried_job = retried.json()["job"]
        assert retried_job["status"] == "queued"
        assert retried_job["task_id"] == "retry-task-1"

        again = await client.post(
            f"/api/v1/admin/jobs/{failed_id}/retry", headers=admin_auth
        )
        assert again.status_code == 409

        cancelled = await client.post(
            f"/api/v1/admin/jobs/{queued_id}/cancel", headers=admin_auth
        )
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["job"]["status"] == "cancelled"

        marked = await client.post(
            f"/api/v1/admin/jobs/{running_id}/mark-failed",
            headers=admin_auth,
            json={"reason": "Worker stopped responding"},
        )
        assert marked.status_code == 200, marked.text
        assert marked.json()["job"]["status"] == "failed"
        assert marked.json()["job"]["error_message"] == "Worker stopped responding"

        not_stuck = await client.post(
            f"/api/v1/admin/jobs/{fresh_id}/mark-failed",
            headers=admin_auth,
            json={"reason": "Not actually stuck"},
        )
        assert not_stuck.status_code == 409

        audit = await client.get(
            "/api/v1/admin/audit-logs?limit=20", headers=admin_auth
        )
        actions = {entry["action"] for entry in audit.json()}
        assert {"job.retry", "job.cancel", "job.mark_failed"} <= actions


@pytest.mark.asyncio
async def test_analytics_admin_flow(session_factory, fake_email_service) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "admin@example.com", full_name="Ada Admin")
        await register_and_verify(client, "one@example.com", full_name="One Member")
        await register_and_verify(client, "two@example.com", full_name="Two Member")
        await promote_to_admin(session_factory, "admin@example.com")
        admin_auth = headers((await login(client, "admin@example.com")).json())
        member_auth = headers((await login(client, "one@example.com")).json())
        owner_id = await user_id_for(session_factory, "one@example.com")

        now = datetime.now(timezone.utc)
        async with session_factory() as session:
            project = Project(owner_id=owner_id, name="Analytics")
            session.add(project)
            await session.flush()
            video = Video(
                owner_id=owner_id,
                project_id=project.id,
                original_name="analytics.mp4",
                storage_key="videos/missing.mp4",
                mime_type="video/mp4",
                size_bytes=10,
                status="completed",
            )
            session.add(video)
            await session.flush()
            completed = Generation(
                video_id=video.id,
                owner_id=owner_id,
                model_name="pillow-template-v1",
                generation_type="teaser",
                launch_date=date(2027, 1, 15),
                status="completed",
            )
            failed = Generation(
                video_id=video.id,
                owner_id=owner_id,
                model_name="pillow-template-v1",
                generation_type="teaser",
                launch_date=date(2027, 2, 15),
                status="failed",
            )
            session.add_all([completed, failed])
            await session.flush()
            session.add(
                Image(
                    generation_id=completed.id,
                    owner_id=owner_id,
                    image_type="teaser",
                    storage_key="images/missing.png",
                    mime_type="image/png",
                )
            )
            session.add(
                Job(
                    owner_id=owner_id,
                    task_type="teaser_generation",
                    status="completed",
                    progress_percentage=100,
                    resource_type="generation",
                    resource_id=completed.id,
                    started_at=now - timedelta(seconds=30),
                    completed_at=now,
                )
            )
            await session.commit()

        assert (await client.get("/api/v1/admin/analytics", headers=member_auth)).status_code == 403

        response = await client.get(
            "/api/v1/admin/analytics?days=7", headers=admin_auth
        )
        assert response.status_code == 200, response.text
        body = response.json()
        summary = body["summary"]
        assert summary["total_users"] == 3
        assert summary["new_users"] == 3
        assert summary["total_admins"] == 1
        assert summary["total_videos"] == 1
        assert summary["completed_videos"] == 1
        assert summary["total_generations"] == 2
        assert summary["completed_generations"] == 1
        assert summary["failed_generations"] == 1
        assert summary["success_rate"] == 50.0
        assert summary["total_images"] == 1
        assert summary["average_processing_seconds"] == 30.0

        assert len(body["daily_registrations"]) == 7
        assert body["daily_registrations"][-1]["value"] == 3
        assert body["daily_generations"][-1]["total"] == 2
        assert body["daily_generations"][-1]["completed"] == 1
        assert body["daily_generations"][-1]["failed"] == 1
        assert body["daily_videos"][-1]["value"] == 1


@pytest.mark.asyncio
async def test_admin_account_management_and_audit(
    session_factory,
    fake_email_service,
) -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        await register_and_verify(client, "admin@example.com", full_name="Ada Admin")
        await register_and_verify(client, "member@example.com", full_name="Mia Member")
        await promote_to_admin(session_factory, "admin@example.com")
        admin_tokens = (await login(client, "admin@example.com")).json()
        admin_auth = headers(admin_tokens)
        member_auth = headers((await login(client, "member@example.com")).json())

        weak = await client.post(
            "/api/v1/admin/users",
            headers=admin_auth,
            json={
                "full_name": "Weak Admin",
                "email": "weak@example.com",
                "password": "weak",
            },
        )
        assert weak.status_code == 422

        created = await client.post(
            "/api/v1/admin/users",
            headers=admin_auth,
            json={
                "full_name": "Bea Backup",
                "email": "backup@example.com",
                "password": STRONG_PASSWORD,
            },
        )
        assert created.status_code == 201, created.text
        backup = created.json()
        assert backup["role"]["name"] == "admin"
        assert backup["is_email_verified"] is True
        assert backup["is_active"] is True

        duplicate = await client.post(
            "/api/v1/admin/users",
            headers=admin_auth,
            json={
                "full_name": "Bea Backup",
                "email": "backup@example.com",
                "password": STRONG_PASSWORD,
            },
        )
        assert duplicate.status_code == 409

        backup_tokens = (await login(client, "backup@example.com")).json()
        backup_auth = headers(backup_tokens)
        assert (await client.get("/api/v1/admin/analytics", headers=backup_auth)).status_code == 200
        assert (await client.get("/api/v1/admin/users", headers=member_auth)).status_code == 403

        admins = await client.get(
            "/api/v1/admin/users?role=admin&page_size=50", headers=admin_auth
        )
        assert admins.status_code == 200, admins.text
        assert admins.json()["total"] == 2

        updated = await client.patch(
            f"/api/v1/admin/users/{backup['id']}",
            headers=admin_auth,
            json={"full_name": "Bea Updated", "email": "bea@example.com"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["full_name"] == "Bea Updated"
        assert updated.json()["email"] == "bea@example.com"

        deactivated = await client.patch(
            f"/api/v1/admin/users/{backup['id']}/status",
            headers=admin_auth,
            json={"is_active": False},
        )
        assert deactivated.status_code == 200, deactivated.text
        assert (await client.get("/api/v1/users/me", headers=backup_auth)).status_code == 401
        blocked_login = await login(client, "bea@example.com")
        assert blocked_login.status_code == 403

        admin_id = (await client.get("/api/v1/users/me", headers=admin_auth)).json()["id"]
        assert (
            await client.patch(
                f"/api/v1/admin/users/{admin_id}/status",
                headers=admin_auth,
                json={"is_active": False},
            )
        ).status_code == 400
        assert (
            await client.delete(f"/api/v1/admin/users/{admin_id}", headers=admin_auth)
        ).status_code == 400

        activated = await client.patch(
            f"/api/v1/admin/users/{backup['id']}/status",
            headers=admin_auth,
            json={"is_active": True},
        )
        assert activated.status_code == 200, activated.text
        assert (await login(client, "bea@example.com")).status_code == 200

        deleted = await client.delete(
            f"/api/v1/admin/users/{backup['id']}", headers=admin_auth
        )
        assert deleted.status_code == 204
        assert (await login(client, "bea@example.com")).status_code == 401

        remaining = await client.get(
            "/api/v1/admin/users?role=admin&page_size=50", headers=admin_auth
        )
        assert remaining.json()["total"] == 1

        audit = await client.get(
            "/api/v1/admin/audit-logs?limit=50", headers=admin_auth
        )
        assert audit.status_code == 200, audit.text
        actions = [entry["action"] for entry in audit.json()]
        assert "admin.create" in actions
        assert "admin.update" in actions
        assert "admin.deactivate" in actions
        assert "admin.activate" in actions
        assert "admin.delete" in actions
