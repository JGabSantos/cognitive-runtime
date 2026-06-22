from datetime import datetime
from sqlalchemy import String, Text, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    objective: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String, default="pending")  # pending|running|done|failed
    project_dir: Mapped[str | None] = mapped_column(String, nullable=True)
    github_repo: Mapped[str | None] = mapped_column(String, nullable=True)   # "username/repo"
    github_pr_url: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    events: Mapped[list["ProjectEvent"]] = relationship("ProjectEvent", back_populates="project", order_by="ProjectEvent.created_at")
    tasks: Mapped[list["ProjectTask"]] = relationship("ProjectTask", back_populates="project", order_by="ProjectTask.created_at")  # type: ignore


class ProjectEvent(Base):
    __tablename__ = "project_events"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), index=True)
    type: Mapped[str] = mapped_column(String)  # user_message|status|file|validation|done|error
    data: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    project: Mapped["Project"] = relationship("Project", back_populates="events")
