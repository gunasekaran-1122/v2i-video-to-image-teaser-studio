import asyncio
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import ensure_utc
from app.models.generation import Generation
from app.models.image import Image
from app.models.job import Job
from app.models.role import Role
from app.models.user import User
from app.models.video import Video
from app.schemas.analytics import (
    AnalyticsResponse,
    AnalyticsSummary,
    DailyCount,
    DailyGenerationCount,
)
from app.services.storage_inventory import scan_storage
from app.services.storage_service import StorageService


class AdminAnalyticsService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _period(days: int) -> tuple[date, datetime, list[date]]:
        safe_days = max(1, min(days, 365))
        today = datetime.now(timezone.utc).date()
        start_date = today - timedelta(days=safe_days - 1)
        start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        dates = [start_date + timedelta(days=offset) for offset in range(safe_days)]
        return today, start, dates

    async def _count(self, stmt) -> int:
        return int((await self.db.execute(stmt)).scalar_one())

    async def overview(self, days: int) -> AnalyticsResponse:
        today, start, dates = self._period(days)

        total_users = await self._count(select(func.count(User.id)))
        new_users = await self._count(
            select(func.count(User.id)).where(User.created_at >= start)
        )
        total_admins = await self._count(
            select(func.count(User.id))
            .join(Role, User.role_id == Role.id)
            .where(Role.name == "admin")
        )
        active_users = await self._count(
            select(func.count(User.id)).where(User.is_active.is_(True))
        )

        total_videos = await self._count(select(func.count(Video.id)))
        completed_videos = await self._count(
            select(func.count(Video.id)).where(Video.status == "completed")
        )
        failed_videos = await self._count(
            select(func.count(Video.id)).where(Video.status == "failed")
        )

        total_generations = await self._count(select(func.count(Generation.id)))
        completed_generations = await self._count(
            select(func.count(Generation.id)).where(
                Generation.status == "completed"
            )
        )
        failed_generations = await self._count(
            select(func.count(Generation.id)).where(Generation.status == "failed")
        )
        total_images = await self._count(select(func.count(Image.id)))

        duration_rows = await self.db.execute(
            select(Job.started_at, Job.completed_at).where(
                Job.started_at.is_not(None),
                Job.completed_at.is_not(None),
                Job.status.in_(("completed", "failed")),
            )
        )
        durations = [
            max(
                0.0,
                (ensure_utc(completed) - ensure_utc(started)).total_seconds(),
            )
            for started, completed in duration_rows.all()
            if started is not None and completed is not None
        ]
        average_processing = (
            round(sum(durations) / len(durations), 1) if durations else None
        )

        registration_rows = await self.db.execute(
            select(User.created_at).where(User.created_at >= start)
        )
        registrations = defaultdict(int)
        for created_at in registration_rows.scalars().all():
            registrations[ensure_utc(created_at).date()] += 1

        generation_rows = await self.db.execute(
            select(Generation.created_at, Generation.status).where(
                Generation.created_at >= start
            )
        )
        generation_daily = defaultdict(lambda: {"total": 0, "completed": 0, "failed": 0})
        for created_at, status in generation_rows.all():
            bucket = generation_daily[ensure_utc(created_at).date()]
            bucket["total"] += 1
            if status == "completed":
                bucket["completed"] += 1
            elif status == "failed":
                bucket["failed"] += 1

        video_rows = await self.db.execute(
            select(Video.created_at).where(Video.created_at >= start)
        )
        videos = defaultdict(int)
        for created_at in video_rows.scalars().all():
            videos[ensure_utc(created_at).date()] += 1

        inventory = await asyncio.to_thread(scan_storage, StorageService().root)
        capacity = max(1, settings.storage_capacity_mb) * 1024 * 1024
        outcomes = completed_generations + failed_generations
        success_rate = (
            round(completed_generations / outcomes * 100, 1) if outcomes else 0.0
        )

        return AnalyticsResponse(
            summary=AnalyticsSummary(
                total_users=total_users,
                new_users=new_users,
                total_admins=total_admins,
                active_users=active_users,
                total_videos=total_videos,
                completed_videos=completed_videos,
                failed_videos=failed_videos,
                total_generations=total_generations,
                completed_generations=completed_generations,
                failed_generations=failed_generations,
                success_rate=success_rate,
                total_images=total_images,
                average_processing_seconds=average_processing,
                used_bytes=inventory.total_bytes,
                capacity_bytes=capacity,
            ),
            daily_registrations=[
                DailyCount(date=day, value=registrations.get(day, 0))
                for day in dates
            ],
            daily_generations=[
                DailyGenerationCount(
                    date=day,
                    total=generation_daily[day]["total"],
                    completed=generation_daily[day]["completed"],
                    failed=generation_daily[day]["failed"],
                )
                for day in dates
            ],
            daily_videos=[
                DailyCount(date=day, value=videos.get(day, 0))
                for day in dates
            ],
            period_days=len(dates),
            generated_at=datetime.now(timezone.utc),
        )
