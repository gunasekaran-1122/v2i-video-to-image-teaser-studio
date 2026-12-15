import asyncio
import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.frame import Frame
from app.models.generation import Generation
from app.models.image import Image
from app.models.product import Product
from app.models.video import Video
from app.services.storage_service import StorageError, StorageService

logger = logging.getLogger(__name__)


class ResourceCleanupService:
    """Collect and remove the files that belong to owned resources.

    Database rows cascade on delete, but files on disk do not. Callers collect
    the keys first, delete the rows, commit, and only then remove the files so a
    failed transaction never destroys stored data.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def video_keys(self, video: Video) -> set[str]:
        keys = {video.storage_key} if video.storage_key else set()
        keys.update(await self._video_derived_keys(video.id))
        return keys

    async def video_derived_keys(self, video_id: uuid.UUID) -> set[str]:
        """Frame and product files produced by processing a video."""
        keys: set[str] = set()
        frame_keys = await self.db.execute(
            select(Frame.storage_key).where(Frame.video_id == video_id)
        )
        keys.update(key for key in frame_keys.scalars().all() if key)
        product_keys = await self.db.execute(
            select(Product.storage_key).where(Product.video_id == video_id)
        )
        keys.update(key for key in product_keys.scalars().all() if key)
        return keys

    async def _video_derived_keys(self, video_id: uuid.UUID) -> set[str]:
        keys = await self.video_derived_keys(video_id)
        generation_ids = select(Generation.id).where(Generation.video_id == video_id)
        image_keys = await self.db.execute(
            select(Image.storage_key).where(Image.generation_id.in_(generation_ids))
        )
        keys.update(key for key in image_keys.scalars().all() if key)
        return keys

    async def generation_keys(self, generation: Generation) -> set[str]:
        image_keys = await self.db.execute(
            select(Image.storage_key).where(Image.generation_id == generation.id)
        )
        return {key for key in image_keys.scalars().all() if key}

    async def project_keys(self, project_id: uuid.UUID) -> set[str]:
        video_ids = select(Video.id).where(Video.project_id == project_id)
        keys: set[str] = set()

        video_keys = await self.db.execute(
            select(Video.storage_key).where(Video.project_id == project_id)
        )
        keys.update(key for key in video_keys.scalars().all() if key)

        frame_keys = await self.db.execute(
            select(Frame.storage_key).where(Frame.video_id.in_(video_ids))
        )
        keys.update(key for key in frame_keys.scalars().all() if key)

        product_keys = await self.db.execute(
            select(Product.storage_key).where(Product.video_id.in_(video_ids))
        )
        keys.update(key for key in product_keys.scalars().all() if key)

        generation_ids = select(Generation.id).where(Generation.video_id.in_(video_ids))
        image_keys = await self.db.execute(
            select(Image.storage_key).where(Image.generation_id.in_(generation_ids))
        )
        keys.update(key for key in image_keys.scalars().all() if key)
        return keys

    @staticmethod
    async def delete_files(keys: set[str]) -> None:
        storage = StorageService()
        for key in keys:
            try:
                await asyncio.to_thread(storage.delete, key)
            except (OSError, StorageError):
                logger.warning("Could not delete stored file %s", key)
