import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.repositories.resource_repository import ResourceRepository
from app.schemas.frame import FrameResponse

router = APIRouter(tags=["frames"])


@router.get("/videos/{video_id}/frames", response_model=list[FrameResponse])
async def list_frames(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[FrameResponse]:
    repository = ResourceRepository(db)
    video = await repository.get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    frames = await repository.list_frames(video)
    return [FrameResponse.model_validate(frame) for frame in frames]


@router.get("/videos/{video_id}/selected-frame", response_model=FrameResponse)
async def selected_frame(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FrameResponse:
    repository = ResourceRepository(db)
    video = await repository.get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    frames = await repository.list_frames(video)
    selected = next((frame for frame in frames if frame.selected), None)
    if selected is None:
        raise HTTPException(status_code=404, detail="Selected frame not available")
    return FrameResponse.model_validate(selected)
