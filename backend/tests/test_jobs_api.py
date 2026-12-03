import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import RecordingRecord, TemplateRecord, TemplateVersionRecord
from app.services.jobs import JobInputError, JobService


def test_jobs_endpoint_reads_persistent_store() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/jobs")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert isinstance(response.json()["items"], list)


def test_start_is_idempotent_and_pins_template_inputs(tmp_path, monkeypatch) -> None:
    recording_path = tmp_path / "lesson.mp4"
    recording_path.write_bytes(b"test video")
    package = tmp_path / "template" / "v1"
    package.mkdir(parents=True)
    (package / "manifest.json").write_text(
        json.dumps({"state": "captured_unverified"}), encoding="utf-8"
    )
    created: list[Path] = []
    registered: list[str] = []

    def clone(**kwargs):
        destination = kwargs["drafts_root"] / "generated"
        destination.mkdir(parents=True)
        created.append(destination)
        return destination, "generated-id", 16_000_000

    monkeypatch.setattr("app.services.jobs.discover_drafts_root", lambda _settings: str(tmp_path))
    monkeypatch.setattr("app.services.jobs.create_editing_draft", clone)
    monkeypatch.setattr(
        "app.services.jobs.register_draft",
        lambda _path, draft_id, _duration: registered.append(draft_id),
    )

    with SessionLocal() as session:
        recording = RecordingRecord(
            path=str(recording_path),
            file_name=recording_path.name,
            source="manual",
            status="READY",
            size_bytes=10,
            duration_ms=480_000,
            probe_state="ok",
            recorded_at=datetime.now(UTC),
        )
        session.add(recording)
        template = TemplateRecord(
            id="template-id",
            name="English",
            kind="captured_template",
            status="needs_materialization",
        )
        session.add(template)
        session.flush()
        version = TemplateVersionRecord(
            template_id=template.id,
            version=1,
            content_hash="a" * 64,
            snapshot_path=str(package),
            format_version="119.0.0",
            app_version="4.6.0",
            analysis_json="{}",
            mapping_json=json.dumps(
                {
                    "variables": [
                        {"slot_id": "text-1", "source": "manual"},
                        {"slot_id": "text-keep", "source": "keep"},
                    ]
                }
            ),
        )
        session.add(version)
        session.flush()
        template.current_version_id = version.id
        session.commit()

        service = JobService(session)
        first = service.start(recording.id, template.id, 1, {"text-1": "Lesson 24"}, "retry-key")
        again = service.start(recording.id, template.id, 1, {"text-1": "Lesson 24"}, "retry-key")
        assert first["id"] == again["id"]
        assert first["status"] == "WAITING_FOR_USER"
        assert first["template_version"] == 1
        assert first["text_values"] == {"text-1": "Lesson 24"}
        assert len(created) == 1
        assert registered == ["generated-id"]
        with pytest.raises(JobInputError, match="different inputs"):
            service.start(recording.id, template.id, 1, {"text-1": "Lesson 25"}, "retry-key")
