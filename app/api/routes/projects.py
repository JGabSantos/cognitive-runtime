import asyncio
import json
from uuid import uuid4
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Security
from app.api.auth import require_api_key
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.infrastructure.database import AsyncSessionLocal, get_db
from app.infrastructure.redis_client import get_async_redis
from app.models.project import Project, ProjectEvent
from app.models.project_task import ProjectTask

router = APIRouter(
    prefix="/api/projects",
    tags=["projects"],
    dependencies=[Security(require_api_key)],
)


class CreateProject(BaseModel):
    objective: str
    push_to_github: bool = False


class SendMessage(BaseModel):
    content: str


async def _load_project_files(project_dir: str) -> list[dict]:
    path = Path(project_dir)
    if not path.exists():
        return []
    skip_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules"}
    skip_ext = {".pyc", ".pyo", ".db", ".sqlite"}
    files = []
    for fp in sorted(path.rglob("*")):
        if fp.is_file() and not any(p in skip_dirs for p in fp.parts) and fp.suffix not in skip_ext:
            try:
                files.append({"path": fp.relative_to(path).as_posix(), "content": fp.read_text(encoding="utf-8", errors="replace")})
            except Exception:
                pass
    return files


@router.get("")
async def list_projects(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Project).order_by(Project.created_at.desc()))
    return [
        {"id": p.id, "name": p.name or p.id[:8], "objective": p.objective, "status": p.status, "project_dir": p.project_dir, "github_repo": p.github_repo, "github_pr_url": p.github_pr_url, "created_at": p.created_at.isoformat() if p.created_at else None}
        for p in result.scalars().all()
    ]


@router.get("/{project_id}/tasks")
async def get_tasks(project_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ProjectTask).where(ProjectTask.project_id == project_id).order_by(ProjectTask.created_at)
    )
    return [
        {"id": t.id, "type": t.type, "system_name": t.system_name, "agent": t.agent, "status": t.status, "retry_count": t.retry_count, "output_data": t.output_data, "created_at": t.created_at.isoformat() if t.created_at else None}
        for t in result.scalars().all()
    ]


@router.post("")
async def create_project(body: CreateProject, db: AsyncSession = Depends(get_db)):
    from app.workers.ai_tasks import plan_project

    project_id = str(uuid4())
    task_id = str(uuid4())

    proj = Project(id=project_id, objective=body.objective, status="running")
    db.add(proj)

    pt = ProjectTask(
        id=task_id,
        project_id=project_id,
        type="plan",
        agent="openai",
        status="queued",
        input_data={"mode": "create", "existing_files": [], "push_to_github": body.push_to_github},
    )
    db.add(pt)

    evt = ProjectEvent(
        id=str(uuid4()),
        project_id=project_id,
        type="user_message",
        data={"type": "user_message", "content": body.objective},
    )
    db.add(evt)
    await db.commit()

    plan_project.delay(project_id, task_id)
    return {"id": project_id, "status": "running"}


@router.post("/{project_id}/cancel", status_code=200)
async def cancel_project(project_id: str, db: AsyncSession = Depends(get_db)):
    from celery.result import AsyncResult

    proj = await db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    if proj.status not in ("running", "pending", "cancelled"):
        raise HTTPException(status_code=409, detail="Project is not running")

    queued_tasks = (await db.execute(
        select(ProjectTask).where(
            ProjectTask.project_id == project_id,
            ProjectTask.status.in_(["queued", "running"]),
        )
    )).scalars().all()

    for pt in queued_tasks:
        try:
            AsyncResult(pt.id).revoke(terminate=False)
        except Exception:
            pass
        pt.status = "failed"

    proj.status = "cancelled"
    await db.commit()

    r = get_async_redis()
    await r.publish(f"project:{project_id}", '{"type":"project_cancelled"}')
    await r.aclose()

    return {"status": "cancelled"}


@router.post("/{project_id}/retry")
async def retry_project(project_id: str, db: AsyncSession = Depends(get_db)):
    from app.workers.ai_tasks import plan_project, generate_system, validate_system, refine_system, write_files
    from sqlalchemy import select

    proj = await db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    if proj.status not in ("failed", "running"):
        raise HTTPException(status_code=409, detail="Project is not in a retryable state")

    # Retry failed tasks AND running tasks that are stuck (no active celery worker picked them up)
    failed_tasks = (await db.execute(
        select(ProjectTask).where(
            ProjectTask.project_id == project_id,
            ProjectTask.status.in_(["failed", "running"]),
        ).order_by(ProjectTask.created_at)
    )).scalars().all()

    if not failed_tasks:
        raise HTTPException(status_code=400, detail="No failed or stuck tasks found")

    task_fn_map = {
        "plan": plan_project,
        "generate": generate_system,
        "validate": validate_system,
        "refine": refine_system,
        "write": write_files,
    }

    # Check which type+system combos are already queued/running to avoid duplicates
    already_queued = (await db.execute(
        select(ProjectTask).where(
            ProjectTask.project_id == project_id,
            ProjectTask.status.in_(["queued", "running"]),
        )
    )).scalars().all()
    queued_keys = {(t.type, t.system_name) for t in already_queued}

    proj.status = "running"
    new_tasks = []
    for ft in failed_tasks:
        key = (ft.type, ft.system_name)
        if key in queued_keys:
            continue  # already queued by a concurrent retry call
        queued_keys.add(key)
        new_id = str(uuid4())
        new_pt = ProjectTask(
            id=new_id,
            project_id=project_id,
            type=ft.type,
            system_name=ft.system_name,
            agent=ft.agent,
            status="queued",
            input_data=ft.input_data,
        )
        db.add(new_pt)
        new_tasks.append((new_id, ft.type))

    await db.commit()

    for new_id, task_type in new_tasks:
        fn = task_fn_map.get(task_type)
        if fn:
            fn.delay(project_id, new_id)

    return {"status": "running", "retried": len(new_tasks)}


@router.post("/{project_id}/messages")
async def send_message(project_id: str, body: SendMessage, db: AsyncSession = Depends(get_db)):
    from app.workers.ai_tasks import plan_project

    proj = await db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    if proj.status == "running":
        raise HTTPException(status_code=409, detail="Project is already running")

    existing_files = await _load_project_files(proj.project_dir or "")
    task_id = str(uuid4())

    # Inherit push_to_github from the original plan task
    from sqlalchemy import select as _select
    original_plan = (await db.execute(
        _select(ProjectTask)
        .where(ProjectTask.project_id == project_id, ProjectTask.type == "plan")
        .order_by(ProjectTask.created_at)
    )).scalars().first()
    push_to_github = (original_plan.input_data or {}).get("push_to_github", False) if original_plan else False

    proj.status = "running"
    proj.objective = body.content

    pt = ProjectTask(
        id=task_id,
        project_id=project_id,
        type="plan",
        agent="openai",
        status="queued",
        input_data={"mode": "modify", "existing_files": existing_files, "push_to_github": push_to_github},
    )
    db.add(pt)

    evt = ProjectEvent(
        id=str(uuid4()),
        project_id=project_id,
        type="user_message",
        data={"type": "user_message", "content": body.content},
    )
    db.add(evt)
    await db.commit()

    plan_project.delay(project_id, task_id)
    return {"status": "running"}


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: str, db: AsyncSession = Depends(get_db)):
    from sqlalchemy import delete

    proj = await db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    await db.execute(delete(ProjectEvent).where(ProjectEvent.project_id == project_id))
    await db.execute(delete(ProjectTask).where(ProjectTask.project_id == project_id))
    await db.delete(proj)
    await db.commit()


@router.get("/{project_id}/stream")
async def stream_events(project_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Project).where(Project.id == project_id).options(
            selectinload(Project.events),
            selectinload(Project.tasks),
        )
    )
    proj = result.scalar_one_or_none()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    past_events = [e.data for e in proj.events]
    past_tasks = [
        {"type": "task_snapshot", "task_id": t.id, "task_type": t.type, "system": t.system_name, "agent": t.agent, "status": t.status, "output_data": t.output_data}
        for t in proj.tasks
    ]
    is_done = proj.status in ("done", "failed")

    async def generate():
        for event in past_events:
            yield f"data: {json.dumps(event)}\n\n"
        for task in past_tasks:
            yield f"data: {json.dumps(task)}\n\n"

        if is_done:
            yield 'data: {"type":"stream_end"}\n\n'
            return

        r = get_async_redis()
        pubsub = r.pubsub()
        await pubsub.subscribe(f"project:{project_id}")
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    yield f"data: {data}\n\n"
                    try:
                        parsed = json.loads(data)
                        if parsed.get("type") in ("project_done", "project_failed", "project_cancelled"):
                            break
                    except Exception:
                        pass
        finally:
            await pubsub.unsubscribe(f"project:{project_id}")
            await r.aclose()
        yield 'data: {"type":"stream_end"}\n\n'

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
