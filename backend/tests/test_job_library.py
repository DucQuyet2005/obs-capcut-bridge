import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.domain.jobs import JobStatus
from app.main import app
from app.models import JobRecord
from app.services.job_library import ArtifactOpenError, JobLibraryService, open_with_shell


def _job(
    *,
    status: str,
    source_path: Path,
    template_path: Path,
    created_at: datetime,
    output_path: Path | None = None,
    draft_path: Path | None = None,
    job_number: int = 1,
) -> JobRecord:
    return JobRecord(
        status=status,
        source_path=str(source_path),
        template_path=str(template_path),
        request_json=json.dumps(
            {
                "recording_id": job_number,
                "template_id": "template-id",
                "template_version": 1,
                "text_values": {"lesson": f"Day {job_number}"},
            }
        ),
        idempotency_key=f"job-library-{job_number}-{status}",
        progress=100 if status == JobStatus.COMPLETED.value else 50,
        message="A test job",
        draft_path=str(draft_path) if draft_path else None,
        output_path=str(output_path) if output_path else None,
        created_at=created_at,
        updated_at=created_at,
    )


def test_job_history_filters_and_paginates_while_counts_stay_global(tmp_path: Path) -> None:
    now = datetime.now(UTC)
    with SessionLocal() as session:
        session.add_all(
            [
                _job(
                    status=JobStatus.COMPLETED.value,
                    source_path=tmp_path / "first.mkv",
                    template_path=tmp_path / "template",
                    created_at=now,
                    job_number=1,
                ),
                _job(
                    status=JobStatus.COMPLETED.value,
                    source_path=tmp_path / "second.mkv",
                    template_path=tmp_path / "template",
                    created_at=now + timedelta(seconds=1),
                    job_number=2,
                ),
                _job(
                    status=JobStatus.FAILED.value,
                    source_path=tmp_path / "failed.mkv",
                    template_path=tmp_path / "template",
                    created_at=now + timedelta(seconds=2),
                    job_number=3,
                ),
            ]
        )
        session.commit()

        result = JobLibraryService(session).list_jobs(
            status=JobStatus.COMPLETED, limit=1, offset=1
        )

    assert result["total"] == 2
    assert result["limit"] == 1
    assert result["offset"] == 1
    assert result["counts"][JobStatus.COMPLETED.value] == 2
    assert result["counts"][JobStatus.FAILED.value] == 1
    assert len(result["items"]) == 1
    assert result["items"][0]["recording_name"] == "first.mkv"
    assert result["items"][0]["text_values"] == {"lesson": "Day 1"}


def test_export_library_contains_only_completed_outputs_and_marks_missing_files(
    tmp_path: Path,
) -> None:
    existing_export = tmp_path / "exports" / "Day 1.mp4"
    existing_export.parent.mkdir()
    existing_export.write_bytes(b"verified output")
    now = datetime.now(UTC)
    with SessionLocal() as session:
        session.add_all(
            [
                _job(
                    status=JobStatus.COMPLETED.value,
                    source_path=tmp_path / "one.mkv",
                    template_path=tmp_path / "template",
                    created_at=now,
                    output_path=existing_export,
                    job_number=11,
                ),
                _job(
                    status=JobStatus.COMPLETED.value,
                    source_path=tmp_path / "missing-source.mkv",
                    template_path=tmp_path / "template",
                    created_at=now + timedelta(seconds=1),
                    output_path=tmp_path / "deleted.mp4",
                    job_number=12,
                ),
                _job(
                    status=JobStatus.WAITING_FOR_USER.value,
                    source_path=tmp_path / "waiting.mkv",
                    template_path=tmp_path / "template",
                    created_at=now + timedelta(seconds=2),
                    output_path=tmp_path / "unverified.mp4",
                    job_number=13,
                ),
            ]
        )
        session.commit()

        result = JobLibraryService(session).list_exports(limit=10, offset=0)

    assert result["total"] == 2
    assert [item["available"] for item in result["items"]] == [False, True]
    assert result["items"][1]["size_bytes"] == len(b"verified output")


def test_open_job_artifact_resolves_allowlisted_path_from_job_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "recording.mkv"
    source.write_bytes(b"recording")
    draft = tmp_path / "draft"
    draft.mkdir()
    opened: list[str] = []
    monkeypatch.setattr(
        "app.services.job_library.open_with_shell", lambda path: opened.append(str(path))
    )
    with SessionLocal() as session:
        record = _job(
            status=JobStatus.COMPLETED.value,
            source_path=source,
            template_path=tmp_path / "template",
            created_at=datetime.now(UTC),
            draft_path=draft,
            output_path=source,
            job_number=21,
        )
        session.add(record)
        session.commit()
        result = JobLibraryService(session).open_artifact(record.id, "source_folder")

    assert result == {"status": "opened", "target": "source_folder"}
    assert opened == [str(tmp_path)]


def test_open_rejects_unverified_or_missing_artifacts(tmp_path: Path) -> None:
    now = datetime.now(UTC)
    with SessionLocal() as session:
        record = _job(
            status=JobStatus.WAITING_FOR_USER.value,
            source_path=tmp_path / "recording.mkv",
            template_path=tmp_path / "template",
            created_at=now,
            output_path=tmp_path / "candidate.mp4",
            job_number=22,
        )
        session.add(record)
        session.commit()
        service = JobLibraryService(session)

        with pytest.raises(ArtifactOpenError, match="verified export") as unverified:
            service.open_artifact(record.id, "output")
        with pytest.raises(ArtifactOpenError, match="missing") as missing:
            service.open_artifact(record.id, "source")

    assert unverified.value.status_code == 409
    assert missing.value.status_code == 409


def test_open_reports_unsupported_platform(tmp_path: Path) -> None:
    source = tmp_path / "recording.mkv"
    with pytest.raises(ArtifactOpenError, match="Windows only") as error:
        open_with_shell(source, platform_name="linux", shell_opener=lambda _path: None)

    assert error.value.status_code == 501


def test_open_api_uses_job_id_and_allowlisted_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "recording.mkv"
    source.write_bytes(b"recording")
    opened: list[str] = []
    monkeypatch.setattr(
        "app.services.job_library.open_with_shell", lambda path: opened.append(str(path))
    )
    with SessionLocal() as session:
        record = _job(
            status=JobStatus.FAILED.value,
            source_path=source,
            template_path=tmp_path / "template",
            created_at=datetime.now(UTC),
            job_number=24,
        )
        session.add(record)
        session.commit()
        job_id = record.id

    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{job_id}/open", json={"target": "source"})
        invalid = client.post(
            f"/api/v1/jobs/{job_id}/open",
            json={"target": "source", "path": str(tmp_path / "unrelated.txt")},
        )

    assert response.status_code == 200
    assert response.json() == {"status": "opened", "target": "source"}
    assert opened == [str(source)]
    assert invalid.status_code == 422
