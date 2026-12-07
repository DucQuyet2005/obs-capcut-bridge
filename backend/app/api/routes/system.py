import asyncio
import platform
from importlib.util import find_spec

from fastapi import APIRouter, Response

from app.api.schemas import SystemStatusResponse
from app.integrations.media.probe import ffprobe_executable, opencv_available
from app.integrations.native_picker import pick_path as _pick_video

router = APIRouter()


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status() -> SystemStatusResponse:
    return SystemStatusResponse(
        status="ready",
        platform=platform.platform(),
        architecture=platform.machine(),
        ffprobe=ffprobe_executable() is not None,
        opencv=opencv_available(),
        obsws_python=find_spec("obsws_python") is not None,
    )


@router.post("/system/pick-video")
async def pick_video(response: Response) -> dict[str, str | None]:
    result = await asyncio.to_thread(_pick_video)
    if result.get("status") == "unavailable":
        response.status_code = 200
    return result


@router.post("/system/pick-folder")
async def pick_folder() -> dict[str, str | None]:
    return await asyncio.to_thread(_pick_video, folder=True)
