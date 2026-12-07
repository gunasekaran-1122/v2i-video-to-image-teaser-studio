import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.frame import Frame
from app.models.generation import Generation
from app.models.image import Image
from app.models.job import Job
from app.models.product import Product
from app.models.video import Video


class ResourceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_video(self, video_id: uuid.UUID, owner_id: uuid.UUID) -> Video | None:
        result = await self.db.execute(select(Video).where(Video.id == video_id, Video.owner_id == owner_id))
        return result.scalar_one_or_none()

    async def list_videos(self, owner_id: uuid.UUID) -> list[Video]:
        result = await self.db.execute(select(Video).where(Video.owner_id == owner_id).order_by(Video.created_at.desc()))
        return list(result.scalars().all())

    async def list_frames(self, video: Video) -> list[Frame]:
        result = await self.db.execute(select(Frame).where(Frame.video_id == video.id).order_by(Frame.quality_score.desc()))
        return list(result.scalars().all())

    async def get_product(self, video: Video) -> Product | None:
        result = await self.db.execute(select(Product).where(Product.video_id == video.id, Product.owner_id == video.owner_id))
        return result.scalar_one_or_none()

    async def list_generations(
        self,
        owner_id: uuid.UUID,
        generation_type: str = "teaser",
    ) -> list[Generation]:
        result = await self.db.execute(
            select(Generation)
            .where(
                Generation.owner_id == owner_id,
                Generation.generation_type == generation_type,
            )
            .order_by(Generation.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_generation(self, generation_id: uuid.UUID, owner_id: uuid.UUID) -> Generation | None:
        result = await self.db.execute(
            select(Generation).where(
                Generation.id == generation_id,
                Generation.owner_id == owner_id,
                Generation.generation_type == "teaser",
            )
        )
        return result.scalar_one_or_none()

    async def list_images(self, generation: Generation) -> list[Image]:
        result = await self.db.execute(select(Image).where(Image.generation_id == generation.id).order_by(Image.created_at))
        return list(result.scalars().all())

    async def get_image(self, image_id: uuid.UUID, owner_id: uuid.UUID) -> Image | None:
        result = await self.db.execute(select(Image).where(Image.id == image_id, Image.owner_id == owner_id))
        return result.scalar_one_or_none()

    async def list_jobs(self, owner_id: uuid.UUID) -> list[Job]:
        result = await self.db.execute(select(Job).where(Job.owner_id == owner_id).order_by(Job.created_at.desc()))
        return list(result.scalars().all())

    async def get_job(self, job_id: uuid.UUID, owner_id: uuid.UUID) -> Job | None:
        result = await self.db.execute(select(Job).where(Job.id == job_id, Job.owner_id == owner_id))
        return result.scalar_one_or_none()
