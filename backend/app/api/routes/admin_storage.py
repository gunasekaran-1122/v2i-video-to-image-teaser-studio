import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.schemas.storage import (
    OrphanCleanupRequest,
    OrphanCleanupResponse,
    OrphanListResponse,
    UploadLimitRequest,
    UserStorageListResponse,
)
from app.schemas.user import UserResponse
from app.services.admin_storage_service import AdminStorageError, AdminStorageService

router = APIRouter(prefix="/admin/storage", tags=["admin storage"])
admin_only = require_role("admin")


def _storage_error(exc: AdminStorageError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("", response_model=UserStorageListResponse)
async def storage_overview(
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserStorageListResponse:
    return await AdminStorageService(db).list_users(search, page, page_size)


@router.patch("/users/{user_id}", response_model=UserResponse)
async def set_user_upload_limit(
    user_id: uuid.UUID,
    request: UploadLimitRequest,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await AdminStorageService(db).set_upload_limit(
            admin, user_id, request.upload_limit_mb
        )
        return UserResponse.model_validate(user)
    except AdminStorageError as exc:
        raise _storage_error(exc) from exc


@router.get("/orphans", response_model=OrphanListResponse)
async def list_orphans(
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> OrphanListResponse:
    return await AdminStorageService(db).list_orphans()


@router.post("/orphans/cleanup", response_model=OrphanCleanupResponse)
async def cleanup_orphans(
    request: OrphanCleanupRequest,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> OrphanCleanupResponse:
    return await AdminStorageService(db).cleanup_orphans(admin, request.keys)
