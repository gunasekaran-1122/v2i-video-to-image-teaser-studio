import asyncio
import logging
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User
from app.services.storage_service import StorageError, StorageService
from app.utils.file_validation import process_profile_photo

logger = logging.getLogger(__name__)


class ProfileError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ProfileService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def update_full_name(self, user: User, full_name: str) -> User:
        cleaned = " ".join(full_name.split())
        if len(cleaned) < 2:
            raise ProfileError("Full name must be at least 2 characters.", 422)
        user.full_name = cleaned
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["role"])
        return user

    async def update_photo(self, user: User, photo: UploadFile) -> User:
        if not photo.filename:
            raise ProfileError("Please choose a profile photo.", 422)

        max_mb = max(1, settings.max_profile_photo_size_mb)
        max_bytes = max_mb * 1024 * 1024
        data = await photo.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ProfileError(
                f"Profile photo must be smaller than {max_mb} MB.",
                413,
            )
        try:
            processed, suffix, _ = await asyncio.to_thread(
                process_profile_photo,
                photo,
                data,
                max_mb,
            )
        except ValueError as exc:
            raise ProfileError(str(exc), 422) from exc

        storage = StorageService()
        try:
            new_key = await asyncio.to_thread(
                storage.save_generated,
                user.id,
                "avatars",
                suffix,
                processed,
            )
        except StorageError as exc:
            raise ProfileError(
                "The profile photo could not be stored. Please try again.",
                500,
            ) from exc

        old_key = user.profile_photo
        user.profile_photo = new_key
        try:
            await self.db.commit()
            await self.db.refresh(user, attribute_names=["role"])
        except Exception:
            await self.db.rollback()
            self._delete(new_key)
            raise

        if old_key and old_key != new_key:
            self._delete(old_key)
        return user

    async def remove_photo(self, user: User) -> User:
        old_key = user.profile_photo
        user.profile_photo = None
        await self.db.commit()
        await self.db.refresh(user, attribute_names=["role"])
        if old_key:
            self._delete(old_key)
        return user

    @staticmethod
    def resolve_photo(user: User) -> Path:
        if not user.profile_photo:
            raise ProfileError("No profile photo has been uploaded.", 404)
        try:
            path = StorageService().resolve(user.profile_photo)
        except StorageError as exc:
            raise ProfileError("Profile photo is unavailable.", 404) from exc
        if not path.is_file():
            raise ProfileError("Profile photo is unavailable.", 404)
        return path

    @staticmethod
    def _delete(storage_key: str) -> None:
        try:
            StorageService().delete(storage_key)
        except (OSError, StorageError):
            logger.warning("Could not remove replaced profile photo")
