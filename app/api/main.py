from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api.routes.projects import router as projects_router
from app.api.routes.usage import router as usage_router
from app.core.config import settings
from app.infrastructure.database import engine
from app.infrastructure.init_db import init_db
from app.infrastructure.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    await init_db()
    yield
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.include_router(projects_router)
app.include_router(usage_router)

_static = Path(__file__).parent.parent / "static"
if _static.exists():
    app.mount("/static", StaticFiles(directory=str(_static)), name="static")


@app.get("/")
async def index():
    html = _static / "index.html"
    if html.exists():
        return FileResponse(str(html))
    return {"status": "ok"}


@app.get("/health")
async def health():
    return {"status": "ok", "environment": settings.app_env}
