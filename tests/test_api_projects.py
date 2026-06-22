"""
Tests for /api/projects endpoints.
All database calls are mocked via the `client` fixture in conftest.py.
"""
from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import make_project, make_task, scalars_of


# ── GET /api/projects ─────────────────────────────────────────────────────────

def test_list_projects_empty(client):
    c, db, _ = client
    db.execute = AsyncMock(return_value=scalars_of([]))
    resp = c.get("/api/projects")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_projects_returns_fields(client):
    c, db, _ = client
    proj = make_project(id="abc", name="my-app", status="done", github_repo="user/my-app")
    db.execute = AsyncMock(return_value=scalars_of([proj]))
    resp = c.get("/api/projects")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == "abc"
    assert data[0]["name"] == "my-app"
    assert data[0]["status"] == "done"
    assert data[0]["github_repo"] == "user/my-app"


# ── POST /api/projects ────────────────────────────────────────────────────────

def test_create_project(client):
    c, db, mock_plan = client
    resp = c.post("/api/projects", json={"objective": "build a todo app"})
    assert resp.status_code == 200
    body = resp.json()
    assert "id" in body
    assert body["status"] == "running"
    mock_plan.delay.assert_called_once()


def test_create_project_missing_objective(client):
    c, _, _ = client
    resp = c.post("/api/projects", json={})
    assert resp.status_code == 422


# ── GET /api/projects/{id}/tasks ──────────────────────────────────────────────

def test_get_tasks_returns_list(client):
    c, db, _ = client
    t1 = make_task(id="t1", type="plan", status="done")
    t2 = make_task(id="t2", type="generate", system_name="api", status="running")
    db.execute = AsyncMock(return_value=scalars_of([t1, t2]))
    resp = c.get("/api/projects/proj-1/tasks")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["id"] == "t1"
    assert data[1]["system_name"] == "api"


# ── POST /api/projects/{id}/messages ─────────────────────────────────────────

def test_send_message_project_not_found(client):
    c, db, _ = client
    db.get = AsyncMock(return_value=None)
    resp = c.post("/api/projects/nonexistent/messages", json={"content": "add auth"})
    assert resp.status_code == 404


def test_send_message_project_running(client):
    c, db, _ = client
    proj = make_project(status="running")
    db.get = AsyncMock(return_value=proj)
    resp = c.post("/api/projects/proj-1/messages", json={"content": "add auth"})
    assert resp.status_code == 409


def test_send_message_ok(client):
    c, db, mock_plan = client
    proj = make_project(status="done", project_dir=None)
    db.get = AsyncMock(return_value=proj)
    with patch("app.api.routes.projects._load_project_files", new=AsyncMock(return_value=[])):
        resp = c.post("/api/projects/proj-1/messages", json={"content": "add dark mode"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"
    mock_plan.delay.assert_called_once()


# ── POST /api/projects/{id}/retry ────────────────────────────────────────────

def test_retry_project_not_found(client):
    c, db, _ = client
    db.get = AsyncMock(return_value=None)
    resp = c.post("/api/projects/nonexistent/retry")
    assert resp.status_code == 404


def test_retry_project_invalid_state(client):
    c, db, _ = client
    proj = make_project(status="done")
    db.get = AsyncMock(return_value=proj)
    resp = c.post("/api/projects/proj-1/retry")
    assert resp.status_code == 409


# ── GET /health ───────────────────────────────────────────────────────────────

def test_health(client):
    c, _, _ = client
    resp = c.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
