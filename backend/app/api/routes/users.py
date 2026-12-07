import mimetypes

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.rate_limit import RateLimitExceeded, client_ip, rate_limiter
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdateRequest
from app.services.profile_service import ProfileError, ProfileService

router = APIRouter(prefix="/users", tags=["users"])


def _profile_error(exc: ProfileError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_me(
    request: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    if request.full_name is not None:
        try:
            return await ProfileService(db).update_full_name(
                current_user, request.full_name
            )
        except ProfileError as exc:
            raise _profile_error(exc) from exc
    return current_user


@router.post("/me/photo", response_model=UserResponse)
async def upload_photo(
    request: Request,
    photo: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        await rate_limiter.hit(f"profile-photo:ip:{client_ip(request)}", 20, 3600)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail=exc.message,
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    try:
        return await ProfileService(db).update_photo(current_user, photo)
    except ProfileError as exc:
        raise _profile_error(exc) from exc


@router.delete("/me/photo", response_model=UserResponse)
async def delete_photo(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        return await ProfileService(db).remove_photo(current_user)
    except ProfileError as exc:
        raise _profile_error(exc) from exc


@router.get("/me/photo")
async def get_photo(current_user: User = Depends(get_current_user)) -> FileResponse:
    try:
        path = ProfileService.resolve_photo(current_user)
    except ProfileError as exc:
        raise _profile_error(exc) from exc
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(
        path,
        media_type=media_type,
        filename=f"profile-{current_user.id}.jpg",
        headers={"Cache-Control": "private, no-store"},
    )
