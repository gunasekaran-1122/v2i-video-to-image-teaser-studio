import logging
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.frame import Frame
from app.models.image import Image
from app.models.product import Product
from app.models.user import User
from app.models.video import Video
from app.repositories.admin_user_repository import AdminUserRepository
from app.repositories.auth_repository import AuthRepository
from app.schemas.user import AdminUserCreateRequest, AdminUserUpdateRequest
from app.services.audit_service import AuditService
from app.services.storage_service import StorageError, StorageService

logger = logging.getLogger(__name__)


class AdminUserError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class AdminUserService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = AdminUserRepository(db)

    async def list_users(
        self,
        search: str | None,
        status_filter: str,
        page: int,
        page_size: int,
        role_filter: str = "all",
    ) -> tuple[list[User], int]:
        cleaned = search.strip() if search else None
        return await self.repository.list_users(
            cleaned or None,
            status_filter,
            page,
            page_size,
            role_filter,
        )

    async def get_user(self, user_id: uuid.UUID) -> User:
        user = await self.repository.get(user_id)
        if user is None:
            raise AdminUserError("User not found.", 404)
        return user

    async def create_admin(
        self,
        actor: User,
        request: AdminUserCreateRequest,
    ) -> User:
        email = str(request.email).strip().lower()
        if await self.repository.get_by_email(email) is not None:
            raise AdminUserError(
                "An account with this email address already exists.",
                409,
            )

        roles = await AuthRepository(self.db).ensure_roles()
        user = User(
            role_id=roles["admin"].id,
            email=email,
            full_name=request.full_name.strip(),
            hashed_password=hash_password(request.password),
            is_active=True,
            is_email_verified=True,
        )
        self.db.add(user)
        try:
            await self.db.flush()
            await self.db.refresh(user, attribute_names=["role"])
            AuditService(self.db).record(
                actor,
                "admin.create",
                "admin",
                target_id=user.id,
                target_label=user.email,
                details={"full_name": user.full_name},
            )
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise AdminUserError(
                "An account with this email address already exists.",
                409,
            ) from exc
        await self.db.refresh(user, attribute_names=["role"])
        return user

    async def update_user(
        self,
        actor: User,
        user_id: uuid.UUID,
        request: AdminUserUpdateRequest,
    ) -> User:
        user = await self.get_user(user_id)
        changed_fields: list[str] = []
        old_email = user.email

        if request.full_name is not None:
            cleaned = " ".join(request.full_name.split())
            if len(cleaned) < 2:
                raise AdminUserError("Full name must be at least 2 characters.", 422)
            if cleaned != user.full_name:
                user.full_name = cleaned
                changed_fields.append("full_name")

        if request.email is not None:
            email = str(request.email).strip().lower()
            if email != user.email:
                existing = await self.repository.get_by_email(email)
                if existing is not None and existing.id != user.id:
                    raise AdminUserError(
                        "An account with this email address already exists.",
                        409,
                    )
                user.email = email
                changed_fields.append("email")

        if changed_fields:
            action = (
                "admin.update" if user.role.name == "admin" else "user.update"
            )
            AuditService(self.db).record(
                actor,
                action,
                "admin" if user.role.name == "admin" else "user",
                target_id=user.id,
                target_label=user.email,
                details={
                    "changed": changed_fields,
                    "old_email": old_email,
                },
            )
            try:
                await self.db.commit()
            except IntegrityError as exc:
                await self.db.rollback()
                raise AdminUserError(
                    "An account with this email address already exists.",
                    409,
                ) from exc
            await self.db.refresh(user, attribute_names=["role"])

        return user

    async def set_active(
        self,
        actor: User,
        user_id: uuid.UUID,
        is_active: bool,
    ) -> User:
        user = await self.get_user(user_id)
        if not is_active and user.id == actor.id:
            raise AdminUserError("You cannot deactivate your own account.", 400)

        if user.is_active != is_active:
            user.is_active = is_active
            if not is_active:
                await AuthRepository(self.db).revoke_all_for_user(user.id)
            target_type = "admin" if user.role.name == "admin" else "user"
            AuditService(self.db).record(
                actor,
                f"{target_type}.{'activate' if is_active else 'deactivate'}",
                target_type,
                target_id=user.id,
                target_label=user.email,
            )
            await self.db.commit()
            await self.db.refresh(user, attribute_names=["role"])

        return user

    async def delete_user(self, actor: User, user_id: uuid.UUID) -> None:
        user = await self.get_user(user_id)
        if user.id == actor.id:
            raise AdminUserError("You cannot delete your own account.", 400)

        storage_keys = await self._collect_storage_keys(user.id)
        if user.profile_photo:
            storage_keys.add(user.profile_photo)

        target_type = "admin" if user.role.name == "admin" else "user"
        AuditService(self.db).record(
            actor,
            f"{target_type}.delete",
            target_type,
            target_id=user.id,
            target_label=user.email,
            details={"full_name": user.full_name},
        )
        await self.repository.delete(user)
        await self.db.commit()
        self._delete_files(storage_keys)

    async def _collect_storage_keys(self, user_id: uuid.UUID) -> set[str]:
        keys: set[str] = set()
        for model in (Video, Frame, Product, Image):
            result = await self.db.execute(
                select(model.storage_key).where(model.owner_id == user_id)
            )
            keys.update(key for key in result.scalars().all() if key)
        return keys

    @staticmethod
    def _delete_files(storage_keys: set[str]) -> None:
        storage = StorageService()
        for key in storage_keys:
            try:
                storage.delete(key)
            except (OSError, StorageError):
                logger.warning("Could not delete stored file %s for deleted user", key)
