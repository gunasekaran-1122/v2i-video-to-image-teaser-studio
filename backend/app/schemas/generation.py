import re
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class GenerationCreate(BaseModel):
    primary_color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    secondary_color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    launch_date: date
    contact_email: EmailStr = Field(max_length=120)
    mobile_number: str = Field(min_length=10, max_length=24)

    @field_validator("primary_color", "secondary_color")
    @classmethod
    def normalize_color(cls, value: str) -> str:
        return value.upper()

    @field_validator("mobile_number")
    @classmethod
    def validate_indian_mobile_number(cls, value: str) -> str:
        number = value.strip()
        digits = re.sub(r"\D", "", number)
        if digits.startswith("0091") and len(digits) == 14:
            digits = digits[4:]
        elif digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        if len(digits) != 10 or digits[0] not in "6789":
            raise ValueError(
                "mobile_number must be a valid 10-digit Indian mobile number, "
                "optionally prefixed with +91"
            )
        return number

    heading: str | None = Field(default=None, max_length=28)
    subheading: str | None = Field(default=None, max_length=24)

    @field_validator("heading", "subheading")
    @classmethod
    def clean_headline_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        return value or None


class GenerationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    video_id: UUID
    primary_color: str | None
    secondary_color: str | None
    launch_date: date | None
    contact_email: str | None
    mobile_number: str | None
    status: str
    progress_percentage: int
    error_message: str | None
    metadata_json: dict | None
    created_at: datetime
    updated_at: datetime
