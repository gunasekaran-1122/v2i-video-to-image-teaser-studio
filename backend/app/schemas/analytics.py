import datetime as dt

from pydantic import BaseModel


class DailyCount(BaseModel):
    date: dt.date
    value: int


class DailyGenerationCount(BaseModel):
    date: dt.date
    total: int
    completed: int
    failed: int


class AnalyticsSummary(BaseModel):
    total_users: int
    new_users: int
    total_admins: int
    active_users: int
    total_videos: int
    completed_videos: int
    failed_videos: int
    total_generations: int
    completed_generations: int
    failed_generations: int
    success_rate: float
    total_images: int
    average_processing_seconds: float | None
    used_bytes: int
    capacity_bytes: int


class AnalyticsResponse(BaseModel):
    summary: AnalyticsSummary
    daily_registrations: list[DailyCount]
    daily_generations: list[DailyGenerationCount]
    daily_videos: list[DailyCount]
    period_days: int
    generated_at: dt.datetime
