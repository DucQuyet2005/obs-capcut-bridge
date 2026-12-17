import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import JobRecord, RecordingRecord, TemplateRecord, TemplateVersionRecord
from app.services.export_settings import save_export_folder
from app.services.export_verification import ExportVerificationError
from app.services.jobs import JobInputError, JobService


def test_jobs_endpoint_reads_persistent_store() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/jobs")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ready"
    assert isinstance(response.json()["items"], list)
    assert response.json()["total"] == 0
    assert response.json()["counts"]["COMPLETED"] == 0


def test_job_library_endpoints_validate_page_parameters() -> None:
    with TestClient(app) as client:
        invalid_jobs = client.get("/api/v1/jobs?limit=101")
        exports = client.get("/api/v1/exports?limit=10&offset=0")
    assert invalid_jobs.status_code == 422
    assert exports.status_code == 200
    assert exports.json() == {
        "status": "ready",
        "items": [],
        "total": 0,
        "limit": 10,
        "offset": 0,
    }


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
        lambda _path, draft_id, _duration, _name=None: registered.append(draft_id),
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
                    ],
                    "export": {"resolution": "1920x1080", "fps": 30},
                }
            ),
        )
        session.add(version)
        session.flush()
        template.current_version_id = version.id
        session.commit()

        service = JobService(session)
        export_folder = tmp_path / "exports"
        export_folder.mkdir()
        save_export_folder(session, str(export_folder))
        first = service.start(recording.id, template.id, 1, {"text-1": "Lesson 24"}, "retry-key")
        changed_folder = tmp_path / "new-exports"
        changed_folder.mkdir()
        save_export_folder(session, str(changed_folder))
        again = service.start(recording.id, template.id, 1, {"text-1": "Lesson 24"}, "retry-key")
        assert first["id"] == again["id"]
        assert first["candidate_path"] == str(export_folder / "Lesson 24.mp4")
        assert again["candidate_path"] == first["candidate_path"]
        assert first["status"] == "QUEUED"
        assert first["template_version"] == 1
        assert first["text_values"] == {"text-1": "Lesson 24"}
        assert len(created) == 1
        assert registered == ["generated-id"]
        with pytest.raises(JobInputError, match="different inputs"):
            service.start(recording.id, template.id, 1, {"text-1": "Lesson 25"}, "retry-key")


def test_verify_output_completes_job_only_after_ffprobe_passes(tmp_path, monkeypatch) -> None:
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "draft_meta_info.json").write_text(json.dumps({"tm_duration": 16_400_000}))
    output = tmp_path / "Day 464.mp4"
    output.write_bytes(b"mp4")
    now = datetime.now(UTC) - timedelta(minutes=1)  # the job predates its export
    with SessionLocal() as session:
        record = JobRecord(
            status="WAITING_FOR_USER",
            source_path="source.mkv",
            template_path="template",
            draft_path=str(draft),
            request_json=json.dumps(
                {"recording_id": 1, "template_id": "template", "template_version": 1}
            ),
            idempotency_key="verify-output-key",
            progress=100,
            message="Export manually in CapCut.",
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()
        job_id = record.id

    monkeypatch.setattr(
        "app.services.jobs.verify_export",
        lambda _path, **_kwargs: {
            "width": 1920,
            "height": 1080,
            "duration_ms": 16_400,
            "has_audio": True,
        },
    )
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/jobs/{job_id}/verify-output", json={"output_path": str(output)}
        )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "COMPLETED"
    assert response.json()["draft_path"] == str(draft)
    assert response.json()["output_path"] == str(output.resolve())


def test_invalid_output_keeps_job_waiting_for_user(tmp_path, monkeypatch) -> None:
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "draft_meta_info.json").write_text(json.dumps({"tm_duration": 16_400_000}))
    now = datetime.now(UTC)
    with SessionLocal() as session:
        record = JobRecord(
            status="WAITING_FOR_USER",
            source_path="source.mkv",
            template_path="template",
            draft_path=str(draft),
            request_json=json.dumps(
                {"recording_id": 1, "template_id": "template", "template_version": 1}
            ),
            idempotency_key="invalid-output-key",
            progress=100,
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()
        job_id = record.id

    def reject_export(*_args, **_kwargs):
        raise ExportVerificationError("export_duration_mismatch", "Duration does not match.")

    monkeypatch.setattr("app.services.jobs.verify_export", reject_export)
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/jobs/{job_id}/verify-output",
            json={"output_path": str(tmp_path / "bad.mp4")},
        )
        state = client.get(f"/api/v1/jobs/{job_id}").json()

    assert response.status_code == 422
    assert response.json()["code"] == "export_duration_mismatch"
    assert state["status"] == "WAITING_FOR_USER"
    assert state["output_path"] is None


def test_source_recording_cannot_be_submitted_as_export(tmp_path) -> None:
    draft = tmp_path / "draft"
    draft.mkdir()
    source = tmp_path / "lesson.mp4"
    source.write_bytes(b"source")
    (draft / "draft_meta_info.json").write_text(json.dumps({"tm_duration": 16_400_000}))
    now = datetime.now(UTC)
    with SessionLocal() as session:
        record = JobRecord(
            status="WAITING_FOR_USER",
            source_path=str(source),
            template_path=str(tmp_path / "template"),
            draft_path=str(draft),
            request_json=json.dumps(
                {"recording_id": 1, "template_id": "template", "template_version": 1}
            ),
            idempotency_key="source-output-conflict",
            progress=90,
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()
        job_id = record.id

    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/jobs/{job_id}/verify-output", json={"output_path": str(source)}
        )

    assert response.status_code == 422
    assert response.json()["code"] == "export_is_source_recording"


def test_cancel_preserves_draft_and_retry_uses_new_job_key(monkeypatch) -> None:
    now = datetime.now(UTC)
    draft = "C:/CapCut/generated/draft"
    with SessionLocal() as session:
        record = JobRecord(
            status="WAITING_FOR_USER",
            source_path="source.mkv",
            template_path="template",
            draft_path=draft,
            request_json=json.dumps(
                {
                    "recording_id": 7,
                    "template_id": "template-id",
                    "template_version": 2,
                    "text_values": {"title": "Lesson 8"},
                }
            ),
            idempotency_key="cancel-retry-original",
            progress=100,
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()
        job_id = record.id

        cancelled = JobService(session).cancel(job_id)

        assert cancelled["status"] == "CANCELLED"
        assert cancelled["draft_path"] == draft

        captured: dict[str, object] = {}

        def start(
            _self, recording_id, template_id, template_version, text_values, idempotency_key
        ):
            captured.update(
                recording_id=recording_id,
                template_id=template_id,
                template_version=template_version,
                text_values=text_values,
                idempotency_key=idempotency_key,
            )
            return {"id": job_id + 1, "status": "WAITING_FOR_USER"}

        monkeypatch.setattr(JobService, "start", start)
        retried = JobService(session).retry(job_id, "cancel-retry-new")

        assert retried["id"] == job_id + 1
        assert captured == {
            "recording_id": 7,
            "template_id": "template-id",
            "template_version": 2,
            "text_values": {"title": "Lesson 8"},
            "idempotency_key": "cancel-retry-new",
        }


def test_manual_verify_rejects_export_older_than_the_job(tmp_path) -> None:
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "draft_meta_info.json").write_text(json.dumps({"tm_duration": 16_400_000}))
    stale = tmp_path / "Old.mp4"
    stale.write_bytes(b"mp4")
    later = datetime.now(UTC) + timedelta(minutes=5)
    with SessionLocal() as session:
        record = JobRecord(
            status="WAITING_FOR_USER",
            source_path="source.mkv",
            template_path="template",
            draft_path=str(draft),
            request_json="{}",
            idempotency_key="stale-export-key",
            progress=90,
            message="m",
            created_at=later,
            updated_at=later,
        )
        session.add(record)
        session.commit()
        job_id = record.id
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/jobs/{job_id}/verify-output", json={"output_path": str(stale)}
        )
    assert response.status_code == 422
    assert response.json()["code"] == "export_not_from_this_job"
