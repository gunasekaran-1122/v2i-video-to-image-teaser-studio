from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_role
from app.db.database import get_db
from app.models.user import User
from app.schemas.audit import AuditLogResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/admin/audit-logs", tags=["admin audit"])
admin_only = require_role("admin")


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    rows = await AuditService(db).recent(limit)
    return [
        AuditLogResponse(
            id=entry.id,
            actor_id=entry.actor_id,
            actor_name=actor.full_name if actor else "Deleted administrator",
            actor_email=actor.email if actor else None,
            action=entry.action,
            target_type=entry.target_type,
            target_id=entry.target_id,
            target_label=entry.target_label,
            details=entry.details,
            created_at=entry.created_at,
        )
        for entry, actor in rows
    ]
