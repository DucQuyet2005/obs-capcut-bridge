from fastapi import APIRouter

from app.api.routes import health, obs, placeholders, system

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(system.router, tags=["system"])
api_router.include_router(obs.router, tags=["obs"])
api_router.include_router(placeholders.router, tags=["workspace"])
