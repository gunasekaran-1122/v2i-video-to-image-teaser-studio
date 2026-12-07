from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr


class AuditLogResponse(BaseModel):
    id: UUID
    actor_id: UUID | None
    actor_name: str
    actor_email: EmailStr | None
    action: str
    target_type: str
    target_id: UUID | None
    target_label: str | None
    details: dict | None
    created_at: datetime
