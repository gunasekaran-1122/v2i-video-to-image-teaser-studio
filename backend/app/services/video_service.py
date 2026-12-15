import asyncio
import uuid
import logging
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.project import Project
from app.models.user import User
from app.models.video import Video
from app.services.storage_inventory import owner_storage_bytes
from app.services.storage_service import StorageService
from app.utils.file_validation import validate_video_upload
from app.utils.video_utils import probe_video

logger = logging.getLogger(__name__)


class VideoNotFoundError(Exception):
    pass


class UploadLimitExceededError(Exception):
    pass


class VideoQueueError(Exception):
    """The upload succeeded but the background job could not be queued."""


class VideoService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.storage = StorageService()

    async def upload(
        self,
        owner_id: uuid.UUID,
        project_id: uuid.UUID,
        upload: UploadFile,
    ) -> Video:
        result = await self.db.execute(
            select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
        )
        project = result.scalar_one_or_none()
        if project is None:
            raise VideoNotFoundError

        data = await upload.read()
        validate_video_upload(upload, len(data), settings.max_upload_size_mb)

        user = await self.db.get(User, owner_id)
        limit_mb = (
            user.upload_limit_mb
            if user is not None and user.upload_limit_mb is not None
            else settings.default_user_upload_limit_mb
        )
        limit_bytes = max(1, limit_mb) * 1024 * 1024
        used_bytes = await asyncio.to_thread(
            owner_storage_bytes, self.storage.root, owner_id
        )
        if used_bytes + len(data) > limit_bytes:
            used_mb = round(used_bytes / (1024 * 1024), 1)
            raise UploadLimitExceededError(
                f"This upload would exceed your {limit_mb} MB storage limit "
                f"({used_mb} MB already used). Ask an administrator to raise "
                "the limit or remove existing files."
            )

        key, path = self.storage.save_upload(owner_id, upload, data)
        try:
            metadata = probe_video(str(path))
        except ValueError:
            self.storage.delete(key)
            raise

        video = Video(
            owner_id=owner_id,
            project_id=project_id,
            original_name=upload.filename or "video",
            storage_key=key,
            mime_type=upload.content_type or "application/octet-stream",
            size_bytes=len(data),
            duration_seconds=metadata["duration_seconds"],
            width=metadata["width"],
            height=metadata["height"],
            fps=metadata["fps"],
            status="uploaded",
            progress_percentage=0,
        )
        self.db.add(video)
        await self.db.commit()
        await self.db.refresh(video)
        from app.models.job import Job
        from app.tasks.video_tasks import process_video

        job = Job(
            owner_id=owner_id,
            task_type="video_processing",
            status="queued",
            progress_percentage=0,
            resource_type="video",
            resource_id=video.id,
        )
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)
        try:
            result = process_video.delay(str(video.id), str(owner_id), str(job.id))
            job.task_id = result.id
        except Exception as exc:
            logger.exception("Could not enqueue video processing job %s", job.id)
            video.status = "failed"
            video.error_message = "Background processing could not be queued"
            job.status = "failed"
            job.error_message = "Background processing could not be queued"
            job.completed_at = datetime.now(timezone.utc)
            await self.db.commit()
            raise VideoQueueError(
                "The video was uploaded, but processing could not be queued. "
                "Check that Redis and the Celery worker are running."
            ) from exc
        await self.db.commit()
        return video
