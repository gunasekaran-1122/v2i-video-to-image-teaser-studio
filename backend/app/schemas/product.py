from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    mime_type: str
    width: int | None
    height: int | None
    confidence: float
    isolation_method: str
    error_message: str | None
    created_at: datetime
