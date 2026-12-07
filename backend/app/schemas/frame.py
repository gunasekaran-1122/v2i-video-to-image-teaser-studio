from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class FrameResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    frame_index: int
    timestamp_seconds: float
    sharpness_score: float
    brightness_score: float
    clarity_score: float
    product_visibility_score: float
    quality_score: float
    selected: bool
    created_at: datetime
