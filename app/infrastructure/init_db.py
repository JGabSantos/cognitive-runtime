from app.infrastructure.database import engine
from app.models.base import Base

from app.models.project import Project, ProjectEvent  # noqa: F401
from app.models.project_task import ProjectTask  # noqa: F401


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
