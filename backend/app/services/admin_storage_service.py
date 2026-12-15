import asyncio
import shutil
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.frame import Frame
from app.models.image import Image
from app.models.pending_registration import PendingRegistration
from app.models.product import Product
from app.models.user import User
from app.models.video import Video
from app.repositories.admin_user_repository import AdminUserRepository
from app.schemas.storage import (
    OrphanCleanupResponse,
    OrphanFile,
    OrphanListResponse,
    StorageSummary,
    UserStorageItem,
    UserStorageListResponse,
)
from app.services.audit_service import AuditService
from app.services.storage_inventory import (
    OwnerUsage,
    StorageInventory,
    eligible_orphans,
    scan_storage,
)
from app.services.storage_service import StorageError, StorageService


class AdminStorageError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class AdminStorageService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = AdminUserRepository(db)
        self.storage = StorageService()

    async def _inventory(self) -> StorageInventory:
        return await asyncio.to_thread(scan_storage, self.storage.root)

    async def _referenced_keys(self) -> set[str]:
        keys: set[str] = set()
        for model in (Video, Frame, Product, Image):
            result = await self.db.execute(select(model.storage_key))
            keys.update(key for key in result.scalars().all() if key)
        result = await self.db.execute(
            select(User.profile_photo).where(User.profile_photo.is_not(None))
        )
        keys.update(key for key in result.scalars().all() if key)
        # A staged sign-up owns its photo until the emailed code is verified.
        result = await self.db.execute(
            select(PendingRegistration.profile_photo).where(
                PendingRegistration.profile_photo.is_not(None)
            )
        )
        keys.update(key for key in result.scalars().all() if key)
        return keys

    def _summary(
        self,
        inventory: StorageInventory,
        orphan_count: int,
        orphan_bytes: int,
    ) -> StorageSummary:
        capacity = max(1, settings.storage_capacity_mb) * 1024 * 1024
        used = inventory.total_bytes
        available = max(0, capacity - used)
        used_percent = round(min(100.0, used / capacity * 100), 1)
        disk_free = disk_total = None
        try:
            usage = shutil.disk_usage(self.storage.root)
            disk_free = usage.free
            disk_total = usage.total
        except OSError:
            pass
        return StorageSummary(
            capacity_bytes=capacity,
            used_bytes=used,
            available_bytes=available,
            used_percent=used_percent,
            default_upload_limit_mb=settings.default_user_upload_limit_mb,
            orphan_count=orphan_count,
            orphan_bytes=orphan_bytes,
            total_files=len(inventory.files),
            disk_free_bytes=disk_free,
            disk_total_bytes=disk_total,
        )

    async def list_users(
        self,
        search: str | None,
        page: int,
        page_size: int,
    ) -> UserStorageListResponse:
        inventory = await self._inventory()
        referenced = await self._referenced_keys()
        orphans = eligible_orphans(
            inventory,
            referenced,
            settings.orphan_min_age_minutes,
        )
        users, total = await self.users.list_users(
            (search or "").strip() or None,
            "all",
            page,
            page_size,
        )

        default_limit = max(1, settings.default_user_upload_limit_mb)
        items: list[UserStorageItem] = []
        for user in users:
            usage = inventory.by_owner.get(user.id, OwnerUsage())
            limit_mb = user.upload_limit_mb or default_limit
            limit_bytes = limit_mb * 1024 * 1024
            by_category = usage.by_category
            items.append(
                UserStorageItem(
                    user_id=user.id,
                    full_name=user.full_name,
                    email=user.email,
                    is_active=user.is_active,
                    role_name=user.role.name,
                    used_bytes=usage.size_bytes,
                    file_count=usage.file_count,
                    profile_photo=user.profile_photo,
                    upload_limit_mb=limit_mb,
                    custom_limit=user.upload_limit_mb is not None,
                    over_limit=usage.size_bytes > limit_bytes,
                    avatar_bytes=by_category.get("avatars", 0),
                    video_bytes=by_category.get("videos", 0),
                    image_bytes=by_category.get("images", 0),
                    frame_bytes=by_category.get("frames", 0),
                    product_bytes=by_category.get("products", 0),
                    other_bytes=sum(
                        value
                        for key, value in by_category.items()
                        if key not in {"avatars", "videos", "images", "frames", "products"}
                    ),
                )
            )

        return UserStorageListResponse(
            summary=self._summary(
                inventory,
                len(orphans),
                sum(file.size_bytes for file in orphans),
            ),
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=(total + page_size - 1) // page_size,
        )

    async def list_orphans(self) -> OrphanListResponse:
        inventory = await self._inventory()
        referenced = await self._referenced_keys()
        orphans = eligible_orphans(
            inventory,
            referenced,
            settings.orphan_min_age_minutes,
        )
        orphans.sort(key=lambda file: (-file.size_bytes, file.key))
        return OrphanListResponse(
            items=[
                OrphanFile(
                    key=file.key,
                    category=file.category,
                    size_bytes=file.size_bytes,
                    modified_at=file.modified_at,
                )
                for file in orphans
            ],
            total=len(orphans),
            total_bytes=sum(file.size_bytes for file in orphans),
            min_age_minutes=settings.orphan_min_age_minutes,
            scanned_at=datetime.now(timezone.utc),
        )

    async def cleanup_orphans(
        self,
        actor: User,
        keys: list[str] | None,
    ) -> OrphanCleanupResponse:
        inventory = await self._inventory()
        referenced = await self._referenced_keys()
        eligible = eligible_orphans(
            inventory,
            referenced,
            settings.orphan_min_age_minutes,
        )
        eligible_by_key = {file.key: file for file in eligible}

        if keys is None:
            selected = eligible
            skipped_keys: list[str] = []
        else:
            requested = list(dict.fromkeys(keys))
            selected = [eligible_by_key[key] for key in requested if key in eligible_by_key]
            skipped_keys = [key for key in requested if key not in eligible_by_key]

        deleted_count = 0
        deleted_bytes = 0
        for file in selected:
            try:
                self.storage.delete(file.key)
            except (OSError, StorageError):
                skipped_keys.append(file.key)
                continue
            deleted_count += 1
            deleted_bytes += file.size_bytes

        AuditService(self.db).record(
            actor,
            "storage.orphans_cleanup",
            "storage",
            target_label="Orphan file cleanup",
            details={
                "deleted_count": deleted_count,
                "deleted_bytes": deleted_bytes,
                "skipped_count": len(skipped_keys),
            },
        )
        await self.db.commit()

        return OrphanCleanupResponse(
            deleted_count=deleted_count,
            deleted_bytes=deleted_bytes,
            skipped_count=len(skipped_keys),
            skipped_keys=skipped_keys,
        )

    async def set_upload_limit(
        self,
        actor: User,
        user_id: uuid.UUID,
        limit_mb: int | None,
    ) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise AdminStorageError("User not found.", 404)

        user.upload_limit_mb = limit_mb
        AuditService(self.db).record(
            actor,
            "storage.limit",
            "user",
            target_id=user.id,
            target_label=user.email,
            details={
                "upload_limit_mb": limit_mb,
                "default_upload_limit_mb": settings.default_user_upload_limit_mb,
            },
        )
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["role"])
        return user
