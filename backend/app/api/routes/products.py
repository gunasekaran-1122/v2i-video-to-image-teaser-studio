import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.repositories.resource_repository import ResourceRepository
from app.schemas.product import ProductResponse

router = APIRouter(tags=["products"])


@router.get("/videos/{video_id}/product", response_model=ProductResponse)
async def get_product(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    repository = ResourceRepository(db)
    video = await repository.get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    product = await repository.get_product(video)
    if product is None:
        raise HTTPException(status_code=404, detail="Product isolation not available")
    return ProductResponse.model_validate(product)
