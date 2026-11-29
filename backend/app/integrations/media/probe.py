import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any

from app.core.config import Settings, settings

PROBE_TIMEOUT_SECONDS = 15


def ffprobe_executable(config: Settings = settings) -> str | None:
    if config.ffprobe_path:
        configured = Path(config.ffprobe_path).expanduser()
        if configured.is_file():
            return str(configured)
        return shutil.which(config.ffprobe_path)
    return shutil.which("ffprobe")


def opencv_available() -> bool:
    try:
        import cv2  # noqa: F401
    except ImportError:
        return False
    return True


def _fps(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A"}:
        return None
    try:
        return float(Fraction(value))
    except (ValueError, ZeroDivisionError):
        return None


def _ffprobe(path: Path, executable: str) -> dict[str, Any]:
    result = subprocess.run(
        [
            executable,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height,avg_frame_rate,r_frame_rate",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=PROBE_TIMEOUT_SECONDS,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "ffprobe failed")
    payload = json.loads(result.stdout)
    video = next(
        (stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"),
        {},
    )
    duration = payload.get("format", {}).get("duration")
    return {
        "duration_ms": round(float(duration) * 1000) if duration is not None else None,
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": _fps(video.get("avg_frame_rate") or video.get("r_frame_rate")),
        "probe_state": "ok",
        "probe_error": None,
    }


def _opencv(path: Path) -> dict[str, Any]:
    import cv2

    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise RuntimeError("OpenCV could not open the video")
        fps_value = capture.get(cv2.CAP_PROP_FPS)
        frames = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        fps = float(fps_value) if fps_value > 0 else None
        return {
            "duration_ms": round(frames / fps * 1000) if fps and frames > 0 else None,
            "width": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)) or None,
            "height": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)) or None,
            "fps": fps,
            "probe_state": "ok",
            "probe_error": None,
        }
    finally:
        capture.release()


def probe_video(path: str | Path, config: Settings = settings) -> dict[str, Any]:
    video_path = Path(path)
    errors: list[str] = []
    executable = ffprobe_executable(config)
    if executable:
        try:
            return _ffprobe(video_path, executable)
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as error:
            errors.append(f"ffprobe: {error}")
    try:
        return _opencv(video_path)
    except (ImportError, OSError, RuntimeError) as error:
        if executable:
            errors.append(f"opencv: {error}")
            return {"probe_state": "failed", "probe_error": "; ".join(errors)}
        if isinstance(error, ImportError):
            return {"probe_state": "unavailable", "probe_error": None}
        return {"probe_state": "failed", "probe_error": str(error)}
