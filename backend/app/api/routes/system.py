import platform

from fastapi import APIRouter

from app.api.schemas import SystemStatusResponse

router = APIRouter()


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status() -> SystemStatusResponse:
    return SystemStatusResponse(
        status="ready", platform=platform.platform(), architecture=platform.machine()
    )
