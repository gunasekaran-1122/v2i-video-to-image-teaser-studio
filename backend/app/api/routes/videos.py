import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.repositories.resource_repository import ResourceRepository
from app.schemas.video import VideoResponse
from app.services.storage_service import StorageService
from app.services.video_service import (
    UploadLimitExceededError,
    VideoNotFoundError,
    VideoService,
)

router = APIRouter(prefix="/videos", tags=["videos"])


@router.post("/upload", response_model=VideoResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    project_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VideoResponse:
    try:
        video = await VideoService(db).upload(current_user.id, project_id, file)
        return VideoResponse.model_validate(video)
    except VideoNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    except UploadLimitExceededError as exc:
        raise HTTPException(status_code=413, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("", response_model=list[VideoResponse])
async def list_videos(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[VideoResponse]:
    videos = await ResourceRepository(db).list_videos(current_user.id)
    return [VideoResponse.model_validate(video) for video in videos]


@router.get("/{video_id}", response_model=VideoResponse)
async def get_video(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VideoResponse:
    video = await ResourceRepository(db).get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    return VideoResponse.model_validate(video)


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    video = await ResourceRepository(db).get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    storage = StorageService()
    storage.delete(video.storage_key)
    await db.delete(video)
    await db.commit()
