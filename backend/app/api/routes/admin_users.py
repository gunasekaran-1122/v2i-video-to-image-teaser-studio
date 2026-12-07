import mimetypes
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import (
    AdminUserCreateRequest,
    AdminUserListResponse,
    AdminUserStatusRequest,
    AdminUserUpdateRequest,
    UserResponse,
)
from app.services.admin_user_service import AdminUserError, AdminUserService
from app.services.profile_service import ProfileError, ProfileService

router = APIRouter(prefix="/admin/users", tags=["admin users"])
admin_only = require_role("admin")


def _admin_error(exc: AdminUserError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("", response_model=AdminUserListResponse)
async def list_users(
    search: str | None = Query(default=None, max_length=200),
    status_filter: Literal["all", "active", "inactive"] = Query(
        default="all", alias="status"
    ),
    role_filter: Literal["all", "user", "admin"] = Query(
        default="all", alias="role"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> AdminUserListResponse:
    items, total = await AdminUserService(db).list_users(
        search, status_filter, page, page_size, role_filter
    )
    return AdminUserListResponse(
        items=[UserResponse.model_validate(user) for user in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_admin(
    request: AdminUserCreateRequest,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await AdminUserService(db).create_admin(admin, request)
        return UserResponse.model_validate(user)
    except AdminUserError as exc:
        raise _admin_error(exc) from exc


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: uuid.UUID,
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await AdminUserService(db).get_user(user_id)
        return UserResponse.model_validate(user)
    except AdminUserError as exc:
        raise _admin_error(exc) from exc


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: uuid.UUID,
    request: AdminUserUpdateRequest,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await AdminUserService(db).update_user(admin, user_id, request)
        return UserResponse.model_validate(user)
    except AdminUserError as exc:
        raise _admin_error(exc) from exc


@router.patch("/{user_id}/status", response_model=UserResponse)
async def set_user_status(
    user_id: uuid.UUID,
    request: AdminUserStatusRequest,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    try:
        user = await AdminUserService(db).set_active(admin, user_id, request.is_active)
        return UserResponse.model_validate(user)
    except AdminUserError as exc:
        raise _admin_error(exc) from exc


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: uuid.UUID,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await AdminUserService(db).delete_user(admin, user_id)
    except AdminUserError as exc:
        raise _admin_error(exc) from exc


@router.get("/{user_id}/photo")
async def get_user_photo(
    user_id: uuid.UUID,
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    try:
        user = await AdminUserService(db).get_user(user_id)
        path = ProfileService.resolve_photo(user)
    except AdminUserError as exc:
        raise _admin_error(exc) from exc
    except ProfileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(
        path,
        media_type=media_type,
        filename=f"profile-{user.id}.jpg",
        headers={"Cache-Control": "private, no-store"},
    )
