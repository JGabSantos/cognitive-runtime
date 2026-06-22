"""Tests for X-API-Key authentication."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from tests.conftest import scalars_of


@pytest.fixture()
def auth_client(monkeypatch):
    """Client with API_KEY enforced."""
    from app.infrastructure.database import get_db
    from app.api.main import app
    from app.core import config

    monkeypatch.setattr(config.settings, "api_key", "secret-key-123")

    db = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.execute = AsyncMock(return_value=scalars_of([]))

    async def fake_get_db():
        yield db

    app.dependency_overrides[get_db] = fake_get_db
    with patch("app.api.main.init_db", new=AsyncMock()):
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c
    app.dependency_overrides.clear()


def test_missing_key_returns_401(auth_client):
    resp = auth_client.get("/api/projects")
    assert resp.status_code == 401


def test_wrong_key_returns_401(auth_client):
    resp = auth_client.get("/api/projects", headers={"X-API-Key": "wrong"})
    assert resp.status_code == 401


def test_correct_key_passes(auth_client):
    resp = auth_client.get("/api/projects", headers={"X-API-Key": "secret-key-123"})
    assert resp.status_code == 200
