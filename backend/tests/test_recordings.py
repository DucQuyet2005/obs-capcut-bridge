import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.integrations.media import probe
from app.integrations.obs.websocket_gateway import ObsGatewayStatus
from app.main import app
from app.models import RecordingRecord
from app.services.recordings import RecordingInputError, RecordingService


@pytest.fixture
def session() -> Session:
    with SessionLocal() as current:
        yield current


def fake_probe(_: str | Path, __: object) -> dict[str, object]:
    return {
        "probe_state": "unavailable",
        "probe_error": None,
        "duration_ms": None,
        "width": None,
        "height": None,
        "fps": None,
    }


def test_register_is_idempotent_and_obs_event_upgrades_source(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.recordings.probe_video", fake_probe)
    video = tmp_path / "lesson.mkv"
    video.write_bytes(b"video")
    service = RecordingService(session)

    first = service.register(video, "manual")
    again = service.register(video.parent / "." / video.name, "folder_scan")
    upgraded = service.register(video, "obs_event")
    session.flush()

    assert first.id == again.id == upgraded.id
    assert upgraded.path == str(video.resolve()).replace("\\", "/")
    assert upgraded.source == "obs_event"
    assert session.query(RecordingRecord).count() == 1


def test_scan_skips_recent_bad_extensions_and_more_than_one_level(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.recordings.probe_video", fake_probe)
    root = tmp_path / "records"
    root.mkdir()
    old = root / "old.mkv"
    old.write_bytes(b"video")
    old_time = (datetime.now(UTC) - timedelta(seconds=10)).timestamp()
    os.utime(old, (old_time, old_time))
    (root / "active.mp4").write_bytes(b"active")
    (root / "notes.txt").write_text("ignore", encoding="utf-8")
    one_level = root / "sub"
    one_level.mkdir()
    nested_video = one_level / "nested.mp4"
    nested_video.write_bytes(b"nested")
    nested_video_time = (datetime.now(UTC) - timedelta(seconds=10)).timestamp()
    os.utime(nested_video, (nested_video_time, nested_video_time))
    two_levels = one_level / "deeper"
    two_levels.mkdir()
    too_deep = two_levels / "deeper.mp4"
    too_deep.write_bytes(b"deep")
    os.utime(too_deep, (nested_video_time, nested_video_time))

    outcome = RecordingService(session).scan([root])
    paths = {record.path for record in session.query(RecordingRecord).all()}

    assert outcome["added"] == 2
    assert outcome["skipped"] >= 2
    assert str(old.resolve()).replace("\\", "/") in paths
    assert (str(nested_video.resolve())).replace("\\", "/") in paths
    assert (str(too_deep.resolve())).replace("\\", "/") not in paths


def test_listing_marks_deleted_files_missing(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.recordings.probe_video", fake_probe)
    video = tmp_path / "gone.mov"
    video.write_bytes(b"video")
    record = RecordingService(session).register(video)
    video.unlink()

    listed = RecordingService(session).list()

    assert listed[0].id == record.id
    assert listed[0].status == "MISSING"


@pytest.mark.parametrize(
    ("path_kind", "expected_code"),
    [("missing", "file_not_found"), ("directory", "is_directory"), ("extension", "unsupported_extension")],
)
def test_manual_register_rejects_invalid_paths(
    session: Session, tmp_path: Path, path_kind: str, expected_code: str
) -> None:
    if path_kind == "missing":
        path = tmp_path / "missing.mkv"
    elif path_kind == "directory":
        path = tmp_path
    else:
        path = tmp_path / "notes.txt"
        path.write_text("not video", encoding="utf-8")

    with pytest.raises(RecordingInputError) as error:
        RecordingService(session).register(path)

    assert error.value.code == expected_code


def test_recordings_api_returns_code_for_bad_file_paths(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("app.services.recordings.probe_video", fake_probe)
    with TestClient(app) as client:
        missing = client.post("/api/v1/recordings", json={"path": str(tmp_path / "gone.mkv")})
        directory = client.post("/api/v1/recordings", json={"path": str(tmp_path)})
        unsupported = tmp_path / "notes.txt"
        unsupported.write_text("no", encoding="utf-8")
        extension = client.post("/api/v1/recordings", json={"path": str(unsupported)})

    assert missing.status_code == directory.status_code == extension.status_code == 422
    assert missing.json()["code"] == "file_not_found"
    assert directory.json()["code"] == "is_directory"
    assert extension.json()["code"] == "unsupported_extension"


def test_recording_and_obs_api_datetimes_include_utc_timezone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("app.services.recordings.probe_video", fake_probe)
    monkeypatch.setattr(
        "app.integrations.obs.websocket_gateway.ObsWebSocketGateway.status",
        lambda _: ObsGatewayStatus(
            state="disabled_or_unreachable",
            connected=False,
            recording_active=False,
            last_event_at=datetime(2026, 11, 29, 12, 52, 15),
            last_error=None,
        ),
    )
    video = tmp_path / "recorded.mkv"
    video.write_bytes(b"video")

    with TestClient(app) as client:
        recording = client.post("/api/v1/recordings", json={"path": str(video)})
        recordings = client.get("/api/v1/recordings")
        obs_status = client.get("/api/v1/obs/status")

    assert recording.status_code == 201
    assert recordings.status_code == obs_status.status_code == 200
    recording_body = recordings.json()["items"][0]
    for field in ("recorded_at", "discovered_at", "created_at", "updated_at"):
        assert recording_body[field].endswith(("Z", "+00:00"))
    assert obs_status.json()["last_event_at"].endswith(("Z", "+00:00"))


def test_probe_falls_back_to_unavailable_without_video_dependencies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(probe, "ffprobe_executable", lambda _: None)
    monkeypatch.setattr(probe, "_opencv", lambda _: (_ for _ in ()).throw(ImportError("missing")))

    result = probe.probe_video(tmp_path / "nothing.mkv")

    assert result == {"probe_state": "unavailable", "probe_error": None}


def test_scan_and_manual_registration_do_not_create_jobs(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.services.recordings.probe_video", fake_probe)
    recording = tmp_path / "intake.ts"
    recording.write_bytes(b"recorded")
    RecordingService(session).register(recording, "obs_event")

    from sqlalchemy import func, select

    from app.models import JobRecord

    assert session.scalar(select(func.count()).select_from(JobRecord)) == 0
