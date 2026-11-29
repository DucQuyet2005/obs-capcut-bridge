from fastapi import APIRouter

from app.api.schemas import ObsStatusResponse
from app.core.config import settings

router = APIRouter()


@router.get("/obs/status", response_model=ObsStatusResponse)
def obs_status() -> ObsStatusResponse:
    return ObsStatusResponse(
        connected=False,
        configured=bool(settings.obs_password),
        host=settings.obs_host,
        port=settings.obs_port,
        message="OBS WebSocket adapter is not connected.",
    )
