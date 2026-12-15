import uuid
from datetime import datetime, timezone

from sqlalchemy import delete

from app.db.database import AsyncSessionLocal
from app.models.frame import Frame
from app.models.product import Product
from app.repositories.resource_repository import ResourceRepository
from app.services.frame_service import FrameService
from app.services.product_isolation_service import ProductIsolationService
from app.services.resource_cleanup_service import ResourceCleanupService
from app.services.storage_service import StorageService
from app.tasks.async_runner import run_async_task
from app.tasks.celery_app import celery_app


@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def process_video(self, video_id: str, owner_id: str, job_id: str) -> str:
    async def run() -> None:
        async with AsyncSessionLocal() as db:
            repository = ResourceRepository(db)
            video = await repository.get_video(uuid.UUID(video_id), uuid.UUID(owner_id))
            job = await repository.get_job(uuid.UUID(job_id), uuid.UUID(owner_id))
            if video is None or job is None:
                return

            # A Celery retry or an admin retry may start with artifacts from the
            # previous attempt. Clear them so frames/products are never
            # duplicated and the unique product row can be inserted again.
            cleanup = ResourceCleanupService(db)
            stale_keys = await cleanup.video_derived_keys(video.id)
            await db.execute(delete(Frame).where(Frame.video_id == video.id))
            await db.execute(delete(Product).where(Product.video_id == video.id))
            await db.commit()
            await cleanup.delete_files(stale_keys)

            video.status = "processing"
            video.progress_percentage = 10
            video.error_message = None
            job.status = "running"
            job.progress_percentage = 10
            job.error_message = None
            job.started_at = datetime.now(timezone.utc)
            job.completed_at = None
            await db.commit()

            try:
                frames = FrameService.extract_frames(video)
                db.add_all(frames)
                video.status = "extracted"
                video.progress_percentage = 55
                job.progress_percentage = 55
                await db.commit()

                selected = next(frame for frame in frames if frame.selected)
                storage = StorageService()
                source = storage.resolve(selected.storage_key)
                output_key = f"products/{owner_id}/{video.id}.png"
                output = storage.resolve(output_key)
                video.status = "processing"
                video.progress_percentage = 70
                job.progress_percentage = 70
                await db.commit()
                isolation = ProductIsolationService().isolate(source, output)

                product = Product(
                    video_id=video.id,
                    owner_id=video.owner_id,
                    storage_key=output_key,
                    mime_type="image/png",
                    width=isolation["width"],
                    height=isolation["height"],
                    confidence=0.65,
                    isolation_method=isolation["method"],
                    metadata_json={
                        "model": isolation["model"],
                        "revision": isolation["revision"],
                    },
                )
                db.add(product)
                video.status = "completed"
                video.progress_percentage = 100
                job.status = "completed"
                job.progress_percentage = 100
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()
            except Exception as exc:
                video.status = "failed"
                video.error_message = str(exc)
                job.status = "failed"
                job.error_message = str(exc)
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()
                raise

    run_async_task(run())
    return video_id
