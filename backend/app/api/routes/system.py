import asyncio
import json
import platform
import subprocess
import sys
from importlib.util import find_spec

from fastapi import APIRouter, Response

from app.api.schemas import SystemStatusResponse
from app.integrations.media.probe import ffprobe_executable, opencv_available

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


def _pick_video() -> dict[str, str | None]:
    if getattr(sys, "frozen", False):
        try:
            import tkinter as tk
            from tkinter import filedialog
        except ImportError:
            return {"status": "unavailable"}
        try:
            root = tk.Tk()
            root.withdraw()
            path = filedialog.askopenfilename(
                filetypes=[("Video files", "*.mkv *.mp4 *.mov *.flv *.ts"), ("All files", "*.*")]
            )
            root.destroy()
            return {"path": path or None}
        except (OSError, RuntimeError, tk.TclError):
            return {"status": "unavailable"}

    script = """
import json
import tkinter as tk
from tkinter import filedialog
root = tk.Tk()
root.withdraw()
path = filedialog.askopenfilename(filetypes=[('Video files', '*.mkv *.mp4 *.mov *.flv *.ts'), ('All files', '*.*')])
root.destroy()
print(json.dumps({'path': path or None}))
"""
    try:
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {"status": "unavailable"}
    if result.returncode:
        return {"status": "unavailable"}
    try:
        payload = json.loads(result.stdout.strip())
    except (json.JSONDecodeError, ValueError):
        return {"status": "unavailable"}
    return {"path": payload.get("path")}


@router.post("/system/pick-video")
async def pick_video(response: Response) -> dict[str, str | None]:
    result = await asyncio.to_thread(_pick_video)
    if result.get("status") == "unavailable":
        response.status_code = 200
    return result
