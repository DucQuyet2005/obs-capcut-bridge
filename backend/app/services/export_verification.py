from __future__ import annotations

import json
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any

from app.core.config import Settings, settings
from app.integrations.media.probe import ffprobe_executable


class ExportVerificationError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


def _fps(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A"}:
        return None
    try:
        return float(Fraction(value))
    except (ValueError, ZeroDivisionError):
        return None


def verify_export(
    output_path: str | Path,
    *,
    target_duration_ms: int,
    expected_width: int | None = None,
    expected_height: int | None = None,
    expected_fps: float | None = None,
    config: Settings = settings,
    duration_tolerance_ms: int = 1_000,
    fps_tolerance: float = 0.5,
) -> dict[str, Any]:
    path = Path(output_path).expanduser()
    if path.suffix.casefold() != ".mp4":
        raise ExportVerificationError("export_not_mp4", "Choose the exported .mp4 file.")
    try:
        if not path.is_file() or path.stat().st_size <= 0:
            raise ExportVerificationError("export_missing", "The MP4 file is missing or empty.")
    except OSError as exc:
        raise ExportVerificationError("export_unreadable", "The MP4 file cannot be read.") from exc

    executable = ffprobe_executable(config)
    if not executable:
        raise ExportVerificationError("ffprobe_unavailable", "ffprobe is required to verify an export.")
    try:
        result = subprocess.run(
            [
                executable,
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,width,height,avg_frame_rate",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ExportVerificationError("export_probe_failed", "ffprobe could not inspect the MP4.") from exc
    if result.returncode:
        raise ExportVerificationError(
            "export_probe_failed", result.stderr.strip() or "ffprobe rejected the MP4 file."
        )
    try:
        payload = json.loads(result.stdout)
        streams = payload.get("streams", [])
        video = next((item for item in streams if item.get("codec_type") == "video"), None)
        audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
        duration_ms = round(float(payload["format"]["duration"]) * 1000)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ExportVerificationError("export_probe_invalid", "ffprobe returned incomplete MP4 metadata.") from exc
    if video is None or audio is None:
        raise ExportVerificationError(
            "export_stream_missing", "The export must contain both video and audio streams."
        )
    if abs(duration_ms - target_duration_ms) > duration_tolerance_ms:
        raise ExportVerificationError(
            "export_duration_mismatch",
            f"Export duration {duration_ms} ms differs from the draft duration "
            f"{target_duration_ms} ms by more than {duration_tolerance_ms} ms.",
        )
    width, height = video.get("width"), video.get("height")
    fps = _fps(video.get("avg_frame_rate"))
    if expected_width and expected_height and (
        width != expected_width or height != expected_height
    ):
        raise ExportVerificationError(
            "export_resolution_mismatch",
            f"Export resolution {width}x{height} does not match the configured "
            f"{expected_width}x{expected_height}.",
        )
    if expected_fps and (fps is None or abs(fps - expected_fps) > fps_tolerance):
        actual = f"{fps:g}" if fps is not None else "unknown"
        raise ExportVerificationError(
            "export_fps_mismatch",
            f"Export frame rate {actual} fps does not match the configured "
            f"{expected_fps:g} fps.",
        )
    return {
        "duration_ms": duration_ms,
        "width": width,
        "height": height,
        "fps": fps,
        "has_audio": True,
        "size_bytes": path.stat().st_size,
    }
