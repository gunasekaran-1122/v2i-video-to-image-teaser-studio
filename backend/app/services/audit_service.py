import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.user import User


class AuditService:
    """Small append-only audit trail for administrative actions.

    Callers add the record in the same transaction as the change they are
    auditing, so a rolled-back action never leaves a misleading log entry.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def record(
        self,
        actor: User,
        action: str,
        target_type: str,
        target_id: uuid.UUID | None = None,
        target_label: str | None = None,
        details: dict | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_id=actor.id if actor is not None else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            target_label=target_label,
            details=details,
        )
        self.db.add(entry)
        return entry

    async def recent(self, limit: int = 20) -> list[tuple[AuditLog, User | None]]:
        result = await self.db.execute(
            select(AuditLog, User)
            .outerjoin(User, AuditLog.actor_id == User.id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
        return list(result.all())
