from fastapi import APIRouter, Request

from app.api.schemas import ObsStatusResponse
from app.core.config import settings
from app.integrations.obs.websocket_gateway import ObsWebSocketGateway

router = APIRouter()


@router.get("/obs/status", response_model=ObsStatusResponse)
def obs_status(request: Request) -> ObsStatusResponse:
    gateway: ObsWebSocketGateway = request.app.state.obs_gateway
    return _response(gateway)


@router.post("/obs/reconnect", response_model=ObsStatusResponse)
def obs_reconnect(request: Request) -> ObsStatusResponse:
    gateway: ObsWebSocketGateway = request.app.state.obs_gateway
    if settings.obs_enabled:
        gateway.reconnect()
    return _response(gateway, reconnect_requested=settings.obs_enabled)


def _response(
    gateway: ObsWebSocketGateway, *, reconnect_requested: bool = False
) -> ObsStatusResponse:
    status = gateway.status()
    if not settings.obs_enabled:
        state = "disabled"
        message = "OBS integration is disabled by OCCB_OBS_ENABLED."
    elif status.state == "connected":
        state = status.state
        message = "Connected to OBS WebSocket."
    elif status.state == "dependency_missing":
        state = status.state
        message = "obsws-python is not installed."
    elif status.state == "auth_failed":
        state = status.state
        message = "OBS WebSocket authentication failed."
    else:
        state = "disabled_or_unreachable"
        message = "OBS WebSocket is unreachable or disabled in OBS."
    if reconnect_requested:
        message = "OBS reconnect requested."
    return ObsStatusResponse(
        connected=status.connected,
        configured=bool(settings.obs_password),
        host=settings.obs_host,
        port=settings.obs_port,
        message=message,
        state=state,
        recording_active=status.recording_active,
        last_event_at=status.last_event_at,
        last_error=status.last_error,
    )
