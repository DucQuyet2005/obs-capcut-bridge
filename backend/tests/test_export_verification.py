import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.export_verification import ExportVerificationError, verify_export


def test_verifies_mp4_streams_and_expected_duration(tmp_path: Path, monkeypatch) -> None:
    output = tmp_path / "lesson.mp4"
    output.write_bytes(b"mp4")
    payload = {
        "format": {"duration": "16.4"},
        "streams": [
            {"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "30/1"},
            {"codec_type": "audio"},
        ],
    }
    monkeypatch.setattr("app.services.export_verification.ffprobe_executable", lambda _config: "ffprobe")
    monkeypatch.setattr(
        "app.services.export_verification.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=json.dumps(payload), stderr=""
        ),
    )

    result = verify_export(output, target_duration_ms=16_400)

    assert result["duration_ms"] == 16_400
    assert result["width"] == 1920
    assert result["fps"] == 30
    assert result["has_audio"] is True


@pytest.mark.parametrize(
    ("expected_width", "expected_height", "expected_fps", "expected_code"),
    [
        (1280, 720, 30, "export_resolution_mismatch"),
        (1920, 1080, 60, "export_fps_mismatch"),
    ],
)
def test_rejects_export_with_wrong_configured_output(
    tmp_path: Path, monkeypatch, expected_width, expected_height, expected_fps, expected_code
) -> None:
    output = tmp_path / "lesson.mp4"
    output.write_bytes(b"mp4")
    payload = {
        "format": {"duration": "16.4"},
        "streams": [
            {"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "30/1"},
            {"codec_type": "audio"},
        ],
    }
    monkeypatch.setattr("app.services.export_verification.ffprobe_executable", lambda _config: "ffprobe")
    monkeypatch.setattr(
        "app.services.export_verification.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=json.dumps(payload), stderr=""
        ),
    )

    with pytest.raises(ExportVerificationError) as error:
        verify_export(
            output,
            target_duration_ms=16_400,
            expected_width=expected_width,
            expected_height=expected_height,
            expected_fps=expected_fps,
        )

    assert error.value.code == expected_code


@pytest.mark.parametrize(
    ("streams", "duration", "expected_code"),
    [
        ([{"codec_type": "video"}], "16.4", "export_stream_missing"),
        ([{"codec_type": "video"}, {"codec_type": "audio"}], "20", "export_duration_mismatch"),
    ],
)
def test_rejects_incomplete_or_wrong_duration_export(
    tmp_path: Path, monkeypatch, streams, duration, expected_code
) -> None:
    output = tmp_path / "lesson.mp4"
    output.write_bytes(b"mp4")
    payload = {"format": {"duration": duration}, "streams": streams}
    monkeypatch.setattr("app.services.export_verification.ffprobe_executable", lambda _config: "ffprobe")
    monkeypatch.setattr(
        "app.services.export_verification.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=json.dumps(payload), stderr=""
        ),
    )

    with pytest.raises(ExportVerificationError) as error:
        verify_export(output, target_duration_ms=16_400)

    assert error.value.code == expected_code


def test_requires_ffprobe(tmp_path: Path, monkeypatch) -> None:
    output = tmp_path / "lesson.mp4"
    output.write_bytes(b"mp4")
    monkeypatch.setattr("app.services.export_verification.ffprobe_executable", lambda _config: None)

    with pytest.raises(ExportVerificationError, match="ffprobe is required"):
        verify_export(output, target_duration_ms=16_400)
