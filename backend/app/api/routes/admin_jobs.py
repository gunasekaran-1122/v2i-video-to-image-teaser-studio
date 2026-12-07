import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.schemas.job import (
    AdminJobDetail,
    AdminJobListResponse,
    JobActionResult,
    JobMarkFailedRequest,
)
from app.services.admin_job_service import AdminJobError, AdminJobService

router = APIRouter(prefix="/admin/jobs", tags=["admin jobs"])
admin_only = require_role("admin")


def _job_error(exc: AdminJobError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("", response_model=AdminJobListResponse)
async def list_jobs(
    status_filter: Literal[
        "all", "queued", "running", "completed", "failed", "cancelled"
    ] = Query(default="all", alias="status"),
    task_type: str = Query(default="all", max_length=50),
    search: str | None = Query(default=None, max_length=200),
    stuck_only: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> AdminJobListResponse:
    return await AdminJobService(db).list_jobs(
        status_filter,
        task_type,
        search,
        stuck_only,
        page,
        page_size,
    )


@router.get("/{job_id}", response_model=AdminJobDetail)
async def get_job(
    job_id: uuid.UUID,
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> AdminJobDetail:
    try:
        return await AdminJobService(db).get_job(job_id)
    except AdminJobError as exc:
        raise _job_error(exc) from exc


@router.post("/{job_id}/retry", response_model=JobActionResult)
async def retry_job(
    job_id: uuid.UUID,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> JobActionResult:
    try:
        job = await AdminJobService(db).retry_job(admin, job_id)
        return JobActionResult(job=job, message="The job was queued again.")
    except AdminJobError as exc:
        raise _job_error(exc) from exc


@router.post("/{job_id}/cancel", response_model=JobActionResult)
async def cancel_job(
    job_id: uuid.UUID,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> JobActionResult:
    try:
        job = await AdminJobService(db).cancel_job(admin, job_id)
        return JobActionResult(job=job, message="The job was cancelled.")
    except AdminJobError as exc:
        raise _job_error(exc) from exc


@router.post("/{job_id}/mark-failed", response_model=JobActionResult)
async def mark_job_failed(
    job_id: uuid.UUID,
    request: JobMarkFailedRequest,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> JobActionResult:
    try:
        job = await AdminJobService(db).mark_failed(admin, job_id, request.reason)
        return JobActionResult(job=job, message="The stuck job was marked as failed.")
    except AdminJobError as exc:
        raise _job_error(exc) from exc
