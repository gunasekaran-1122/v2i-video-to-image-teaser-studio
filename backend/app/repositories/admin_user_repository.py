import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.role import Role
from app.models.user import User


class AdminUserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _select(self):
        return select(User).options(selectinload(User.role))

    async def list_users(
        self,
        search: str | None,
        status_filter: str,
        page: int,
        page_size: int,
        role_filter: str = "all",
    ) -> tuple[list[User], int]:
        filters = []
        if role_filter and role_filter != "all":
            filters.append(
                User.role_id.in_(select(Role.id).where(Role.name == role_filter))
            )
        if search:
            pattern = f"%{search}%"
            filters.append(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                )
            )
        if status_filter == "active":
            filters.append(User.is_active.is_(True))
        elif status_filter == "inactive":
            filters.append(User.is_active.is_(False))

        count_stmt = select(func.count()).select_from(User)
        stmt = self._select()
        for clause in filters:
            count_stmt = count_stmt.where(clause)
            stmt = stmt.where(clause)

        total = int((await self.db.execute(count_stmt)).scalar_one())
        stmt = (
            stmt.order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.db.execute(stmt)).scalars().all())
        return items, total

    async def get(self, user_id: uuid.UUID) -> User | None:
        result = await self.db.execute(self._select().where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def delete(self, user: User) -> None:
        await self.db.delete(user)
