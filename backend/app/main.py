import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from alembic import command
from app.api.router import api_router
from app.core.config import settings
from app.core.errors import install_exception_handlers
from app.core.logging import configure_logging
from app.integrations.obs.websocket_gateway import ObsWebSocketGateway
from app.services.obs_intake import register_obs_recording
from app.workers.capcut_worker import CapCutJobQueue
from app.workers.draft_watcher import DraftWatcher

obs_gateway = ObsWebSocketGateway(settings, register_obs_recording)
draft_watcher = DraftWatcher(settings)


@asynccontextmanager
async def lifespan(application: FastAPI):
    configure_logging()
    migration_config = Config(str(BACKEND_RESOURCES / "alembic.ini"))
    migration_config.set_main_option("script_location", str(BACKEND_RESOURCES / "alembic"))
    command.upgrade(migration_config, "head")
    application.state.obs_gateway = obs_gateway
    application.state.draft_watcher = draft_watcher
    capcut_worker = CapCutJobQueue(settings)
    application.state.capcut_worker = capcut_worker
    try:
        # Inside the try so a failing start still stops whatever already started, and
        # one failing stop() cannot skip the others.
        draft_watcher.start()
        if settings.obs_enabled:
            obs_gateway.start()
        await capcut_worker.start()
        yield
    finally:
        for stop in (capcut_worker.stop, draft_watcher.stop, obs_gateway.stop):
            if stop == obs_gateway.stop and not settings.obs_enabled:
                continue
            try:
                result = stop()
                if hasattr(result, "__await__"):
                    await result
            except Exception:
                logging.getLogger(__name__).exception("Shutdown step failed")


app = FastAPI(title="OBS CapCut Bridge", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"]
)
install_exception_handlers(app)
app.include_router(api_router, prefix="/api/v1")
if getattr(sys, "frozen", False):
    BACKEND_RESOURCES = Path(sys._MEIPASS)
    FRONTEND_DIST = BACKEND_RESOURCES / "frontend" / "dist"
else:
    PROJECT_ROOT = Path(__file__).resolve().parents[2]
    BACKEND_RESOURCES = Path(__file__).resolve().parents[1]
    FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    if (FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> FileResponse:
        requested = (FRONTEND_DIST / path).resolve()
        if requested.is_relative_to(FRONTEND_DIST.resolve()) and requested.is_file():
            return FileResponse(requested)
        # index.html references hashed bundles; never let a dock (CEF) cache a stale copy.
        return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-cache"})
