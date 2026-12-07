import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.repositories.resource_repository import ResourceRepository
from app.schemas.image import ImageResponse
from app.services.storage_service import StorageError, StorageService

router = APIRouter(tags=["images"])


@router.get("/generations/{generation_id}/images", response_model=list[ImageResponse])
async def list_images(
    generation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ImageResponse]:
    repository = ResourceRepository(db)
    generation = await repository.get_generation(generation_id, current_user.id)
    if generation is None:
        raise HTTPException(status_code=404, detail="Generation not found")
    images = await repository.list_images(generation)
    return [ImageResponse.model_validate(image) for image in images]


@router.get("/images/{image_id}/download")
async def download_image(
    image_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    repository = ResourceRepository(db)
    image = await repository.get_image(image_id, current_user.id)
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found")
    try:
        path = StorageService().resolve(image.storage_key)
    except StorageError:
        raise HTTPException(status_code=404, detail="Image file not found")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Image file not found")
    return FileResponse(path, media_type=image.mime_type, filename=f"{image.id}.{image.mime_type.rsplit('/', 1)[-1]}")
