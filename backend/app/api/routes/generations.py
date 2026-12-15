import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.generation import Generation
from app.models.job import Job
from app.models.user import User
from app.repositories.resource_repository import ResourceRepository
from app.schemas.generation import GenerationCreate, GenerationResponse
from app.services.product_isolation_service import ProductIsolationService
from app.services.resource_cleanup_service import ResourceCleanupService
from app.services.storage_service import StorageError, StorageService
from app.tasks.generation_tasks import generate_teaser
from app.services.image_composition_service import HEADING, SUBHEADING, TEMPLATE_VERSION

router = APIRouter(tags=["generations"])
logger = logging.getLogger(__name__)


@router.post("/videos/{video_id}/generations", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
async def create_generation(
    video_id: uuid.UUID,
    request: GenerationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GenerationResponse:
    repository = ResourceRepository(db)
    video = await repository.get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    if video.status != "completed":
        raise HTTPException(
            status_code=409,
            detail=(
                "Video processing is not complete yet "
                f"(status: {video.status}); wait before generating a teaser"
            ),
        )
    product = await repository.get_product(video)
    if product is None:
        raise HTTPException(
            status_code=409,
            detail="Product isolation is not ready; wait for video processing to finish",
        )
    try:
        product_path = StorageService().resolve(product.storage_key)
    except StorageError as exc:
        logger.warning("Product storage key is invalid for video %s", video.id)
        raise HTTPException(
            status_code=409,
            detail="Product isolation file is not available; process the video again",
        ) from exc
    if not ProductIsolationService.is_valid_isolated_image(product_path):
        raise HTTPException(
            status_code=409,
            detail="Product isolation is not ready; process the video again",
        )

    heading = request.heading or HEADING
    subheading = request.subheading or SUBHEADING
    generation = Generation(
        video_id=video.id,
        owner_id=current_user.id,
        prompt=None,
        generation_type="teaser",
        model_name="pillow-template-v1",
        contact_email=str(request.contact_email),
        mobile_number=request.mobile_number,
        primary_color=request.primary_color,
        secondary_color=request.secondary_color,
        launch_date=request.launch_date,
        status="queued",
        progress_percentage=0,
        metadata_json={
            "template": TEMPLATE_VERSION,
            "stage": "queued",
            "heading": heading,
            "subheading": subheading,
            "headline": f"{heading} {subheading}",
            "primary_color": request.primary_color,
            "secondary_color": request.secondary_color,
            "launch_date": request.launch_date.isoformat(),
        },
    )
    db.add(generation)
    await db.commit()
    await db.refresh(generation)
    job = Job(
        owner_id=current_user.id,
        task_type="teaser_generation",
        status="queued",
        progress_percentage=0,
        resource_type="generation",
        resource_id=generation.id,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    try:
        result = generate_teaser.delay(
            str(generation.id),
            str(current_user.id),
            str(job.id),
        )
        job.task_id = result.id
    except Exception:
        logger.exception("Could not enqueue teaser generation job %s", job.id)
        generation.status = "failed"
        generation.error_message = "Could not enqueue teaser generation"
        job.status = "failed"
        job.error_message = "Could not enqueue teaser generation"
        job.completed_at = datetime.now(timezone.utc)
        await db.commit()
        raise HTTPException(
            status_code=503,
            detail="Could not enqueue teaser generation",
        )
    await db.commit()
    return GenerationResponse.model_validate(generation)


@router.get("/generations", response_model=list[GenerationResponse])
async def list_generations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[GenerationResponse]:
    generations = await ResourceRepository(db).list_generations(current_user.id)
    return [GenerationResponse.model_validate(item) for item in generations]


@router.get("/generations/{generation_id}", response_model=GenerationResponse)
async def get_generation(
    generation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GenerationResponse:
    generation = await ResourceRepository(db).get_generation(generation_id, current_user.id)
    if generation is None:
        raise HTTPException(status_code=404, detail="Generation not found")
    return GenerationResponse.model_validate(generation)


@router.delete("/generations/{generation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_generation(
    generation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    generation = await ResourceRepository(db).get_generation(generation_id, current_user.id)
    if generation is None:
        raise HTTPException(status_code=404, detail="Generation not found")
    cleanup = ResourceCleanupService(db)
    keys = await cleanup.generation_keys(generation)
    await db.delete(generation)
    await db.commit()
    await cleanup.delete_files(keys)
