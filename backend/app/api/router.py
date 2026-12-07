from fastapi import APIRouter

from app.api.routes import (
    capcut,
    health,
    obs,
    placeholders,
    recordings,
    settings,
    system,
    template_suggestions,
    templates,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(system.router, tags=["system"])
api_router.include_router(settings.router, tags=["settings"])
api_router.include_router(obs.router, tags=["obs"])
api_router.include_router(recordings.router, tags=["recordings"])
api_router.include_router(capcut.router, tags=["capcut"])
api_router.include_router(templates.router, tags=["templates"])
api_router.include_router(template_suggestions.router, tags=["template-suggestions"])
api_router.include_router(placeholders.router, tags=["workspace"])
