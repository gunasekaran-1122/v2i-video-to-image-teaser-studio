from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class StorageSummary(BaseModel):
    capacity_bytes: int
    used_bytes: int
    available_bytes: int
    used_percent: float
    default_upload_limit_mb: int
    orphan_count: int
    orphan_bytes: int
    total_files: int
    disk_free_bytes: int | None = None
    disk_total_bytes: int | None = None


class UserStorageItem(BaseModel):
    user_id: UUID
    full_name: str
    email: EmailStr
    is_active: bool
    role_name: str
    used_bytes: int
    file_count: int
    profile_photo: str | None = None
    upload_limit_mb: int
    custom_limit: bool
    over_limit: bool
    avatar_bytes: int
    video_bytes: int
    image_bytes: int
    frame_bytes: int
    product_bytes: int
    other_bytes: int


class UserStorageListResponse(BaseModel):
    summary: StorageSummary
    items: list[UserStorageItem]
    total: int
    page: int
    page_size: int
    pages: int


class UploadLimitRequest(BaseModel):
    upload_limit_mb: int | None = Field(default=None, ge=1, le=1_048_576)


class OrphanFile(BaseModel):
    key: str
    category: str
    size_bytes: int
    modified_at: datetime


class OrphanListResponse(BaseModel):
    items: list[OrphanFile]
    total: int
    total_bytes: int
    min_age_minutes: int
    scanned_at: datetime


class OrphanCleanupRequest(BaseModel):
    keys: list[str] | None = Field(default=None, max_length=10_000)


class OrphanCleanupResponse(BaseModel):
    deleted_count: int
    deleted_bytes: int
    skipped_count: int
    skipped_keys: list[str]
