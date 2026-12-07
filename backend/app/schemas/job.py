from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AdminJobItem(BaseModel):
    id: UUID
    task_id: str | None
    task_type: str
    status: str
    progress_percentage: int
    resource_type: str | None
    resource_id: UUID | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    duration_seconds: int | None
    is_stuck: bool
    owner_id: UUID
    owner_name: str
    owner_email: EmailStr
    resource_label: str | None
    resource_status: str | None


class AdminJobListResponse(BaseModel):
    items: list[AdminJobItem]
    total: int
    page: int
    page_size: int
    pages: int
    counts: dict[str, int]
    stuck_count: int


class AdminJobDetail(AdminJobItem):
    owner_role: str
    owner_is_active: bool
    metadata_json: dict | None
    resource_details: dict | None


class JobMarkFailedRequest(BaseModel):
    reason: str = Field(
        default="Marked as failed by an administrator.",
        min_length=3,
        max_length=500,
    )


class JobActionResult(BaseModel):
    job: AdminJobItem
    message: str


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: str | None
    task_type: str
    status: str
    progress_percentage: int
    resource_type: str | None
    resource_id: UUID | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
