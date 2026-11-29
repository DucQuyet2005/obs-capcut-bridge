import os
from pathlib import Path

from app.core.config import Settings
from app.database import SessionLocal
from app.services.recordings import RecordingService


def _write_profile(name: str, text: str) -> None:
    profile = Path(os.environ["APPDATA"]) / "obs-studio" / "basic" / "profiles" / name
    profile.mkdir(parents=True, exist_ok=True)
    (profile / "basic.ini").write_text(text, encoding="utf-8-sig")


def _dirs() -> set[str]:
    config = Settings(recording_dirs=[])
    with SessionLocal() as session:
        return {p.as_posix().casefold() for p in RecordingService(session, config).default_directories()}


def test_advanced_mode_profile_uses_rec_file_path_not_simple_file_path() -> None:
    _write_profile(
        "adv",
        "[Output]\nMode=Advanced\n[SimpleOutput]\nFilePath=C:/unused/simple\n"
        "[AdvOut]\nRecFilePath=D:/rec/advanced\nFFFilePath=D:/rec/ffmpeg\nRecType=Standard\n",
    )
    found = _dirs()
    assert "d:/rec/advanced" in found
    assert "c:/unused/simple" not in found
    assert "d:/rec/ffmpeg" not in found


def test_simple_mode_profile_uses_simple_file_path() -> None:
    _write_profile(
        "simple",
        "[Output]\nMode=Simple\n[SimpleOutput]\nFilePath=D:/rec/simple\n[AdvOut]\nRecFilePath=D:/x\n",
    )
    found = _dirs()
    assert "d:/rec/simple" in found
    assert "d:/x" not in found


def test_advanced_ffmpeg_output_also_scans_ff_file_path() -> None:
    _write_profile(
        "ff",
        "[Output]\nMode=Advanced\n[AdvOut]\nRecType=FFmpeg\nRecFilePath=D:/rec/a\nFFFilePath=D:/rec/ff\n",
    )
    assert {"d:/rec/a", "d:/rec/ff"} <= _dirs()
