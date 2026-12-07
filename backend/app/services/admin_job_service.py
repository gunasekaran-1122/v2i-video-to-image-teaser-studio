import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import ensure_utc
from app.models.frame import Frame
from app.models.generation import Generation
from app.models.image import Image
from app.models.job import Job
from app.models.product import Product
from app.models.user import User
from app.models.video import Video
from app.repositories.admin_job_repository import AdminJobRepository
from app.schemas.job import AdminJobDetail, AdminJobItem, AdminJobListResponse
from app.services.audit_service import AuditService
from app.services.storage_service import StorageError, StorageService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

VIDEO_TASK = "video_processing"
GENERATION_TASK = "teaser_generation"
ACTIVE_STATUSES = ("queued", "running")


class AdminJobError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class AdminJobService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = AdminJobRepository(db)

    @staticmethod
    def _cutoff() -> datetime:
        return datetime.now(timezone.utc) - timedelta(
            minutes=max(0, settings.stuck_job_minutes)
        )

    @staticmethod
    def _is_stuck(job: Job, cutoff: datetime) -> bool:
        if job.status not in ACTIVE_STATUSES:
            return False
        reference = job.started_at or job.created_at
        if reference is None:
            return False
        return ensure_utc(reference) < cutoff

    @staticmethod
    def _duration(job: Job, now: datetime) -> int | None:
        if job.started_at is None:
            return None
        start = ensure_utc(job.started_at)
        end = ensure_utc(job.completed_at) if job.completed_at is not None else now
        return max(0, int((end - start).total_seconds()))

    async def _resource_maps(
        self,
        jobs: list[Job],
    ) -> tuple[dict[uuid.UUID, tuple[str, str]], dict[uuid.UUID, tuple[str, str]]]:
        video_ids = {
            job.resource_id
            for job in jobs
            if job.resource_type == "video" and job.resource_id is not None
        }
        generation_ids = {
            job.resource_id
            for job in jobs
            if job.resource_type == "generation" and job.resource_id is not None
        }
        videos: dict[uuid.UUID, tuple[str, str]] = {}
        generations: dict[uuid.UUID, tuple[str, str]] = {}
        if video_ids:
            result = await self.db.execute(
                select(Video.id, Video.original_name, Video.status).where(
                    Video.id.in_(video_ids)
                )
            )
            videos = {
                row.id: (row.original_name, row.status) for row in result.all()
            }
        if generation_ids:
            result = await self.db.execute(
                select(
                    Generation.id,
                    Generation.launch_date,
                    Generation.status,
                ).where(Generation.id.in_(generation_ids))
            )
            generations = {
                row.id: (
                    f"Teaser · {row.launch_date.isoformat()}"
                    if row.launch_date
                    else "Teaser generation",
                    row.status,
                )
                for row in result.all()
            }
        return videos, generations

    def _item(
        self,
        job: Job,
        user: User,
        videos: dict[uuid.UUID, tuple[str, str]],
        generations: dict[uuid.UUID, tuple[str, str]],
        now: datetime,
        cutoff: datetime,
    ) -> AdminJobItem:
        label = status = None
        if job.resource_type == "video" and job.resource_id in videos:
            label, status = videos[job.resource_id]
        elif job.resource_type == "generation" and job.resource_id in generations:
            label, status = generations[job.resource_id]
        return AdminJobItem(
            id=job.id,
            task_id=job.task_id,
            task_type=job.task_type,
            status=job.status,
            progress_percentage=job.progress_percentage,
            resource_type=job.resource_type,
            resource_id=job.resource_id,
            error_message=job.error_message,
            started_at=job.started_at,
            completed_at=job.completed_at,
            created_at=job.created_at,
            duration_seconds=self._duration(job, now),
            is_stuck=self._is_stuck(job, cutoff),
            owner_id=user.id,
            owner_name=user.full_name,
            owner_email=user.email,
            resource_label=label,
            resource_status=status,
        )

    async def list_jobs(
        self,
        status_filter: str,
        task_type: str | None,
        search: str | None,
        stuck_only: bool,
        page: int,
        page_size: int,
    ) -> AdminJobListResponse:
        cutoff = self._cutoff()
        rows, total = await self.repository.list_jobs(
            status_filter,
            task_type,
            (search or "").strip() or None,
            stuck_only,
            cutoff,
            page,
            page_size,
        )
        jobs = [job for job, _user in rows]
        videos, generations = await self._resource_maps(jobs)
        now = datetime.now(timezone.utc)
        items = [
            self._item(job, user, videos, generations, now, cutoff)
            for job, user in rows
        ]
        counts = await self.repository.status_counts()
        for status in ("queued", "running", "completed", "failed", "cancelled"):
            counts.setdefault(status, 0)
        return AdminJobListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=(total + page_size - 1) // page_size,
            counts=counts,
            stuck_count=await self.repository.stuck_count(cutoff),
        )

    async def _details(
        self,
        job: Job,
        user: User,
        videos: dict[uuid.UUID, tuple[str, str]],
        generations: dict[uuid.UUID, tuple[str, str]],
    ) -> AdminJobDetail:
        now = datetime.now(timezone.utc)
        cutoff = self._cutoff()
        base = self._item(job, user, videos, generations, now, cutoff)
        resource_details: dict | None = None

        if job.resource_type == "video" and job.resource_id is not None:
            video = await self.db.get(Video, job.resource_id)
            if video is not None:
                resource_details = {
                    "kind": "video",
                    "id": str(video.id),
                    "original_name": video.original_name,
                    "project_id": str(video.project_id),
                    "mime_type": video.mime_type,
                    "size_bytes": video.size_bytes,
                    "duration_seconds": video.duration_seconds,
                    "width": video.width,
                    "height": video.height,
                    "fps": video.fps,
                    "status": video.status,
                    "progress_percentage": video.progress_percentage,
                    "error_message": video.error_message,
                    "created_at": video.created_at.isoformat(),
                }
        elif job.resource_type == "generation" and job.resource_id is not None:
            generation = await self.db.get(Generation, job.resource_id)
            if generation is not None:
                video = await self.db.get(Video, generation.video_id)
                resource_details = {
                    "kind": "generation",
                    "id": str(generation.id),
                    "video_id": str(generation.video_id),
                    "video_name": video.original_name if video else None,
                    "launch_date": (
                        generation.launch_date.isoformat()
                        if generation.launch_date
                        else None
                    ),
                    "status": generation.status,
                    "progress_percentage": generation.progress_percentage,
                    "error_message": generation.error_message,
                    "created_at": generation.created_at.isoformat(),
                }

        return AdminJobDetail(
            **base.model_dump(),
            owner_role=user.role.name,
            owner_is_active=user.is_active,
            metadata_json=job.metadata_json,
            resource_details=resource_details,
        )

    async def get_job(self, job_id: uuid.UUID) -> AdminJobDetail:
        row = await self.repository.get(job_id)
        if row is None:
            raise AdminJobError("Job not found.", 404)
        job, user = row
        videos, generations = await self._resource_maps([job])
        return await self._details(job, user, videos, generations)

    async def _delete_files(self, keys: set[str]) -> None:
        storage = StorageService()
        for key in keys:
            try:
                await asyncio.to_thread(storage.delete, key)
            except (OSError, StorageError):
                logger.warning("Could not delete stored file %s during job retry", key)

    async def _reset_job(self, job: Job) -> None:
        job.status = "queued"
        job.progress_percentage = 0
        job.error_message = None
        job.started_at = None
        job.completed_at = None
        job.task_id = None

    async def _enqueue(self, job: Job, video: Video | None, generation: Generation | None) -> None:
        try:
            if job.task_type == VIDEO_TASK and video is not None:
                from app.tasks.video_tasks import process_video

                result = await asyncio.to_thread(
                    process_video.delay,
                    str(video.id),
                    str(job.owner_id),
                    str(job.id),
                )
            elif job.task_type == GENERATION_TASK and generation is not None:
                from app.tasks.generation_tasks import generate_teaser

                result = await asyncio.to_thread(
                    generate_teaser.delay,
                    str(generation.id),
                    str(job.owner_id),
                    str(job.id),
                )
            else:
                raise AdminJobError("This job type cannot be retried.", 400)
        except AdminJobError:
            raise
        except Exception as exc:
            logger.exception("Could not enqueue retried job %s", job.id)
            now = datetime.now(timezone.utc)
            job.status = "failed"
            job.error_message = "Could not enqueue the retried job"
            job.completed_at = now
            if video is not None:
                video.status = "failed"
                video.error_message = "Could not enqueue the retried job"
            if generation is not None:
                generation.status = "failed"
                generation.error_message = "Could not enqueue the retried job"
            await self.db.commit()
            raise AdminJobError(
                "Could not enqueue the job. Check that Redis and the Celery worker are running.",
                503,
            ) from exc

        job.task_id = result.id
        await self.db.commit()

    async def retry_job(self, actor: User, job_id: uuid.UUID) -> AdminJobDetail:
        row = await self.repository.get(job_id)
        if row is None:
            raise AdminJobError("Job not found.", 404)
        job, user = row
        if job.status != "failed":
            raise AdminJobError("Only failed jobs can be retried.", 409)
        if job.task_type not in (VIDEO_TASK, GENERATION_TASK):
            raise AdminJobError("This job type cannot be retried.", 400)

        now = datetime.now(timezone.utc)
        video: Video | None = None
        generation: Generation | None = None
        old_files: set[str] = set()

        if job.task_type == VIDEO_TASK:
            if job.resource_id is None:
                raise AdminJobError("This job has no linked video.", 400)
            video = await self.db.get(Video, job.resource_id)
            if video is None or video.owner_id != job.owner_id:
                raise AdminJobError("The linked video no longer exists.", 404)

            frame_keys = await self.db.execute(
                select(Frame.storage_key).where(Frame.video_id == video.id)
            )
            product_keys = await self.db.execute(
                select(Product.storage_key).where(Product.video_id == video.id)
            )
            old_files.update(key for key in frame_keys.scalars().all() if key)
            old_files.update(key for key in product_keys.scalars().all() if key)
            await self.db.execute(delete(Frame).where(Frame.video_id == video.id))
            await self.db.execute(delete(Product).where(Product.video_id == video.id))
            video.status = "uploaded"
            video.progress_percentage = 0
            video.error_message = None
        else:
            if job.resource_id is None:
                raise AdminJobError("This job has no linked generation.", 400)
            generation = await self.db.get(Generation, job.resource_id)
            if generation is None or generation.owner_id != job.owner_id:
                raise AdminJobError("The linked generation no longer exists.", 404)

            image_keys = await self.db.execute(
                select(Image.storage_key).where(
                    Image.generation_id == generation.id
                )
            )
            old_files.update(key for key in image_keys.scalars().all() if key)
            await self.db.execute(
                delete(Image).where(Image.generation_id == generation.id)
            )
            generation.status = "queued"
            generation.progress_percentage = 0
            generation.error_message = None
            generation.metadata_json = {
                **(generation.metadata_json or {}),
                "stage": "queued",
            }

        await self._reset_job(job)
        AuditService(self.db).record(
            actor,
            "job.retry",
            "job",
            target_id=job.id,
            target_label=job.task_type,
            details={"resource_type": job.resource_type, "created_at": now.isoformat()},
        )
        await self.db.commit()
        await self._delete_files(old_files)
        await self._enqueue(job, video, generation)

        videos, generations = await self._resource_maps([job])
        return await self._details(job, user, videos, generations)

    async def _revoke_task(self, task_id: str | None, terminate: bool) -> None:
        if not task_id:
            return

        def revoke() -> None:
            try:
                celery_app.control.revoke(task_id, terminate=terminate, reply=False)
            except Exception:  # broker unavailable must not break the admin action
                logger.warning("Could not revoke Celery task %s", task_id, exc_info=True)

        await asyncio.to_thread(revoke)

    async def cancel_job(self, actor: User, job_id: uuid.UUID) -> AdminJobDetail:
        row = await self.repository.get(job_id)
        if row is None:
            raise AdminJobError("Job not found.", 404)
        job, user = row
        if job.status not in ACTIVE_STATUSES:
            raise AdminJobError("Only queued or running jobs can be cancelled.", 409)

        was_running = job.status == "running"
        now = datetime.now(timezone.utc)
        reason = "Cancelled by an administrator."
        job.status = "cancelled"
        job.completed_at = now
        job.error_message = reason

        if job.resource_type == "video" and job.resource_id is not None:
            resource = await self.db.get(Video, job.resource_id)
            if resource is not None:
                resource.status = "cancelled"
                resource.error_message = reason
        elif job.resource_type == "generation" and job.resource_id is not None:
            resource = await self.db.get(Generation, job.resource_id)
            if resource is not None:
                resource.status = "cancelled"
                resource.error_message = reason

        AuditService(self.db).record(
            actor,
            "job.cancel",
            "job",
            target_id=job.id,
            target_label=job.task_type,
            details={"was_running": was_running},
        )
        await self.db.commit()
        await self._revoke_task(job.task_id, terminate=was_running)

        videos, generations = await self._resource_maps([job])
        return await self._details(job, user, videos, generations)

    async def mark_failed(
        self,
        actor: User,
        job_id: uuid.UUID,
        reason: str,
    ) -> AdminJobDetail:
        row = await self.repository.get(job_id)
        if row is None:
            raise AdminJobError("Job not found.", 404)
        job, user = row
        cutoff = self._cutoff()
        if job.status not in ACTIVE_STATUSES or not self._is_stuck(job, cutoff):
            raise AdminJobError(
                "This job is not stuck yet. Wait for the stuck threshold before marking it failed.",
                409,
            )

        was_running = job.status == "running"
        now = datetime.now(timezone.utc)
        message = " ".join(reason.split()) or "Marked as failed by an administrator."
        job.status = "failed"
        job.progress_percentage = 100
        job.error_message = message
        job.completed_at = now

        if job.resource_type == "video" and job.resource_id is not None:
            resource = await self.db.get(Video, job.resource_id)
            if resource is not None:
                resource.status = "failed"
                resource.progress_percentage = 100
                resource.error_message = message
        elif job.resource_type == "generation" and job.resource_id is not None:
            resource = await self.db.get(Generation, job.resource_id)
            if resource is not None:
                resource.status = "failed"
                resource.progress_percentage = 100
                resource.error_message = message

        AuditService(self.db).record(
            actor,
            "job.mark_failed",
            "job",
            target_id=job.id,
            target_label=job.task_type,
            details={"reason": message},
        )
        await self.db.commit()
        await self._revoke_task(job.task_id, terminate=was_running)

        videos, generations = await self._resource_maps([job])
        return await self._details(job, user, videos, generations)
