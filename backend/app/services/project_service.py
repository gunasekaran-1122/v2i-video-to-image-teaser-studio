import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.services.resource_cleanup_service import ResourceCleanupService


class ProjectNotFoundError(Exception):
    pass


class ProjectService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = ProjectRepository(db)

    async def create(self, owner: User, request: ProjectCreate) -> Project:
        project = await self.repository.create(
            owner_id=owner.id,
            name=request.name.strip(),
            description=request.description.strip()
            if request.description is not None
            else None,
        )
        await self.db.commit()
        await self.db.refresh(project)
        return project

    async def list(self, owner: User) -> list[Project]:
        return await self.repository.list_for_owner(owner.id)

    async def get(self, owner: User, project_id: uuid.UUID) -> Project:
        project = await self.repository.get_for_owner(project_id, owner.id)
        if project is None:
            raise ProjectNotFoundError
        return project

    async def update(
        self,
        owner: User,
        project_id: uuid.UUID,
        request: ProjectUpdate,
    ) -> Project:
        project = await self.repository.get_for_owner(project_id, owner.id)
        if project is None:
            raise ProjectNotFoundError

        if request.name is not None:
            project.name = request.name.strip()
        if "description" in request.model_fields_set:
            project.description = (
                request.description.strip()
                if request.description is not None
                else None
            )

        await self.db.commit()
        await self.db.refresh(project)
        return project

    async def delete(self, owner: User, project_id: uuid.UUID) -> None:
        project = await self.repository.get_for_owner(project_id, owner.id)
        if project is None:
            raise ProjectNotFoundError

        cleanup = ResourceCleanupService(self.db)
        keys = await cleanup.project_keys(project.id)
        await self.repository.delete(project)
        await self.db.commit()
        await cleanup.delete_files(keys)
