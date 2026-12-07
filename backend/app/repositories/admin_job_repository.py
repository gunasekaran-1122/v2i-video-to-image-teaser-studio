import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.user import User


class AdminJobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @staticmethod
    def _select():
        return (
            select(Job, User)
            .join(User, Job.owner_id == User.id)
            .options(selectinload(User.role))
        )

    @staticmethod
    def _stuck_clause(cutoff: datetime):
        return (
            Job.status.in_(("queued", "running")),
            func.coalesce(Job.started_at, Job.created_at) < cutoff,
        )

    async def list_jobs(
        self,
        status_filter: str,
        task_type: str | None,
        search: str | None,
        stuck_only: bool,
        stuck_cutoff: datetime,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[Job, User]], int]:
        filters = []
        if status_filter and status_filter != "all":
            filters.append(Job.status == status_filter)
        if task_type and task_type != "all":
            filters.append(Job.task_type == task_type)
        if search:
            pattern = f"%{search}%"
            filters.append(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    Job.task_type.ilike(pattern),
                )
            )
        if stuck_only:
            filters.extend(self._stuck_clause(stuck_cutoff))

        count_stmt = (
            select(func.count(Job.id))
            .select_from(Job)
            .join(User, Job.owner_id == User.id)
        )
        stmt = self._select()
        for clause in filters:
            count_stmt = count_stmt.where(clause)
            stmt = stmt.where(clause)

        total = int((await self.db.execute(count_stmt)).scalar_one())
        stmt = (
            stmt.order_by(Job.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self.db.execute(stmt)).all())
        return rows, total

    async def get(self, job_id: uuid.UUID) -> tuple[Job, User] | None:
        result = await self.db.execute(self._select().where(Job.id == job_id))
        row = result.first()
        return (row[0], row[1]) if row else None

    async def status_counts(self) -> dict[str, int]:
        result = await self.db.execute(
            select(Job.status, func.count(Job.id)).group_by(Job.status)
        )
        return {status: int(count) for status, count in result.all()}

    async def stuck_count(self, stuck_cutoff: datetime) -> int:
        status_clause, time_clause = self._stuck_clause(stuck_cutoff)
        result = await self.db.execute(
            select(func.count(Job.id)).where(status_clause, time_clause)
        )
        return int(result.scalar_one())
