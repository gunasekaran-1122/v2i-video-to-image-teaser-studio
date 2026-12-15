import asyncio
import logging
import uuid
from datetime import datetime, timezone
from time import perf_counter

from sqlalchemy import delete

from app.db.database import AsyncSessionLocal
from app.models.image import Image
from app.repositories.resource_repository import ResourceRepository
from app.services.resource_cleanup_service import ResourceCleanupService
from app.services.image_composition_service import (
    HEADING,
    SUBHEADING,
    TEMPLATE_VERSION,
    ImageCompositionService,
)
from app.services.product_isolation_service import ProductIsolationService
from app.services.storage_service import StorageService
from app.tasks.async_runner import run_async_task
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def generate_teaser(generation_id: str, owner_id: str, job_id: str) -> str:
    async def run() -> None:
        started = perf_counter()
        async with AsyncSessionLocal() as db:
            repository = ResourceRepository(db)
            generation = await repository.get_generation(
                uuid.UUID(generation_id),
                uuid.UUID(owner_id),
            )
            job = await repository.get_job(uuid.UUID(job_id), uuid.UUID(owner_id))
            if generation is None or job is None:
                logger.error(
                    "Teaser task references a missing generation or job: %s",
                    generation_id,
                )
                return

            # Make retries idempotent: remove teaser images and files left by a
            # previous attempt before rendering the current one.
            cleanup = ResourceCleanupService(db)
            stale_keys = await cleanup.generation_keys(generation)
            await db.execute(delete(Image).where(Image.generation_id == generation.id))
            await db.commit()
            await cleanup.delete_files(stale_keys)

            saved = generation.metadata_json or {}
            heading = saved.get("heading") or HEADING
            subheading = saved.get("subheading") or SUBHEADING
            text = {
                "heading": heading,
                "subheading": subheading,
                "headline": f"{heading} {subheading}",
            }

            generation.status = "processing"
            generation.progress_percentage = 10
            generation.error_message = None
            generation.metadata_json = {
                "template": TEMPLATE_VERSION,
                "stage": "preparing_product",
                **text,
            }
            job.status = "running"
            job.progress_percentage = 10
            job.error_message = None
            job.started_at = datetime.now(timezone.utc)
            job.completed_at = None
            await db.commit()

            try:
                video = await repository.get_video(
                    generation.video_id,
                    generation.owner_id,
                )
                if video is None:
                    raise RuntimeError("Video not found")
                product = await repository.get_product(video)
                if product is None:
                    raise RuntimeError(
                        "Product isolation is not ready; video processing must finish"
                    )

                storage = StorageService()
                product_path = storage.resolve(product.storage_key)
                if not ProductIsolationService.is_valid_isolated_image(product_path):
                    raise RuntimeError(
                        "Isolated product image is missing or invalid; "
                        "process the video again"
                    )
                if (
                    generation.primary_color is None
                    or generation.secondary_color is None
                    or generation.launch_date is None
                    or generation.contact_email is None
                    or generation.mobile_number is None
                ):
                    raise RuntimeError("Teaser template settings are incomplete")

                generation.progress_percentage = 35
                generation.metadata_json = {
                    "template": TEMPLATE_VERSION,
                    "stage": "compositing",
                    **text,
                    "primary_color": generation.primary_color,
                    "secondary_color": generation.secondary_color,
                    "launch_date": generation.launch_date.isoformat(),
                }
                job.progress_percentage = 35
                await db.commit()

                output_key = f"images/{owner_id}/{generation.id}.png"
                output_path = storage.resolve(output_key)
                dimensions = await asyncio.to_thread(
                    ImageCompositionService().composite,
                    product_path,
                    output_path,
                    primary_color=generation.primary_color,
                    secondary_color=generation.secondary_color,
                    launch_date=generation.launch_date,
                    contact_email=generation.contact_email,
                    mobile_number=generation.mobile_number,
                    heading=heading,
                    subheading=subheading,
                )

                metadata = {
                    "template": TEMPLATE_VERSION,
                    "stage": "completed",
                    **text,
                    "primary_color": generation.primary_color,
                    "secondary_color": generation.secondary_color,
                    "launch_date": generation.launch_date.isoformat(),
                    "width": dimensions["width"],
                    "height": dimensions["height"],
                    "product_reused": True,
                }
                db.add(
                    Image(
                        generation_id=generation.id,
                        owner_id=generation.owner_id,
                        image_type="teaser",
                        storage_key=output_key,
                        mime_type="image/png",
                        width=dimensions["width"],
                        height=dimensions["height"],
                        size_bytes=dimensions["size_bytes"],
                        metadata_json=metadata,
                    )
                )
                generation.status = "completed"
                generation.progress_percentage = 100
                generation.metadata_json = metadata
                job.status = "completed"
                job.progress_percentage = 100
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()
                logger.info(
                    "Teaser %s completed in %.1f seconds",
                    generation_id,
                    perf_counter() - started,
                )
            except Exception as exc:
                generation.status = "failed"
                generation.error_message = str(exc)
                generation.progress_percentage = 100
                generation.metadata_json = {
                    "template": TEMPLATE_VERSION,
                    "stage": "failed",
                    **text,
                }
                job.status = "failed"
                job.error_message = str(exc)
                job.progress_percentage = 100
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()
                logger.exception("Teaser generation failed for %s", generation_id)
                raise

    run_async_task(run())
    return generation_id
