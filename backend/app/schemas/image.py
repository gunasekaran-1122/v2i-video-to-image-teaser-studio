from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    image_type: str
    mime_type: str
    width: int | None
    height: int | None
    size_bytes: int | None
    metadata_json: dict | None
    created_at: datetime
