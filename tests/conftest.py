"""
Shared test fixtures.
DB is fully mocked — no real Postgres required to run the test suite.
Celery tasks are patched so .delay() never hits Redis.
"""
import os
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# Provide minimal env vars before the app modules load
os.environ.setdefault("APP_NAME", "cognitive-runtime-test")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("API_HOST", "127.0.0.1")
os.environ.setdefault("API_PORT", "8000")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
os.environ.setdefault("OPENAI_API_KEY", "test-openai")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini")
os.environ.setdefault("CLAUDE_API_KEY", "test-claude")
os.environ.setdefault("DEEPSEEK_API_KEY", "test-deepseek")
os.environ.setdefault("API_KEY", "")  # auth disabled by default in tests


def make_project(
    id="proj-1",
    name="test-project",
    objective="build a todo app",
    status="done",
    project_dir=None,
    github_repo=None,
    github_pr_url=None,
    created_at=None,
):
    p = MagicMock()
    p.id = id
    p.name = name
    p.objective = objective
    p.status = status
    p.project_dir = project_dir
    p.github_repo = github_repo
    p.github_pr_url = github_pr_url
    p.created_at = created_at or datetime(2024, 1, 1, tzinfo=timezone.utc)
    p.events = []
    p.tasks = []
    return p


def make_task(
    id="task-1",
    type="plan",
    system_name=None,
    agent="openai",
    status="done",
    retry_count=0,
    output_data=None,
    created_at=None,
):
    t = MagicMock()
    t.id = id
    t.type = type
    t.system_name = system_name
    t.agent = agent
    t.status = status
    t.retry_count = retry_count
    t.output_data = output_data or {}
    t.created_at = created_at or datetime(2024, 1, 1, tzinfo=timezone.utc)
    return t


def scalars_of(items):
    """Build the chained mock SQLAlchemy returns for execute().scalars().all()."""
    result = MagicMock()
    result.scalars.return_value.all.return_value = items
    result.scalar_one_or_none.return_value = items[0] if items else None
    return result


@pytest.fixture()
def db():
    """Fake AsyncSession."""
    session = AsyncMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.get = AsyncMock(return_value=None)
    session.execute = AsyncMock(return_value=scalars_of([]))
    return session


@pytest.fixture()
def client(db):
    """TestClient with DB overridden via dependency_overrides and Celery patched."""
    from app.infrastructure.database import get_db
    from app.api.main import app

    async def fake_get_db():
        yield db

    app.dependency_overrides[get_db] = fake_get_db

    with (
        patch("app.workers.ai_tasks.plan_project") as mock_plan,
        patch("app.workers.ai_tasks.generate_system"),
        patch("app.workers.ai_tasks.validate_system"),
        patch("app.workers.ai_tasks.refine_system"),
        patch("app.workers.ai_tasks.write_files"),
        patch("app.api.main.init_db", new=AsyncMock()),
    ):
        mock_plan.delay = MagicMock()
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c, db, mock_plan

    app.dependency_overrides.clear()
