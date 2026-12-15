import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.repositories.resource_repository import ResourceRepository
from app.schemas.video import VideoResponse
from app.services.resource_cleanup_service import ResourceCleanupService
from app.services.storage_service import StorageError, StorageService
from app.services.video_service import (
    UploadLimitExceededError,
    VideoNotFoundError,
    VideoQueueError,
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
    except VideoQueueError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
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


@router.get("/{video_id}/file")
async def download_video(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    video = await ResourceRepository(db).get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    try:
        path = StorageService().resolve(video.storage_key)
    except StorageError:
        raise HTTPException(status_code=404, detail="Video file not found")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Video file not found")
    return FileResponse(path, media_type=video.mime_type)


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(
    video_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    video = await ResourceRepository(db).get_video(video_id, current_user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    cleanup = ResourceCleanupService(db)
    keys = await cleanup.video_keys(video)
    await db.delete(video)
    await db.commit()
    await cleanup.delete_files(keys)
