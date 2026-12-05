from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.domain.jobs import JobStatus, transition
from app.integrations.capcut.catalog import CatalogError, register_draft
from app.integrations.capcut.discovery import discover_drafts_root
from app.integrations.capcut.draft_cloner import DraftCloneError, create_editing_draft
from app.models import JobRecord, RecordingRecord, TemplateRecord, TemplateVersionRecord
from app.services.export_verification import ExportVerificationError, verify_export


class JobInputError(ValueError):
    def __init__(self, code: str, detail: str, status_code: int = 422) -> None:
        super().__init__(detail)
        self.code = code
        self.status_code = status_code


class JobService:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _detail(record: JobRecord) -> dict[str, Any]:
        inputs = json.loads(record.request_json or "{}")
        return {
            "id": record.id,
            "status": record.status,
            "recording_id": inputs.get("recording_id"),
            "template_id": inputs.get("template_id"),
            "template_version": inputs.get("template_version"),
            "text_values": inputs.get("text_values", {}),
            "progress": record.progress,
            "message": record.message,
            "draft_path": record.draft_path,
            "output_path": record.output_path,
            "error": {"code": record.error, "detail": record.message, "retryable": True}
            if record.error
            else None,
            "created_at": record.created_at,
        }

    def start(
        self,
        recording_id: int,
        template_id: str,
        template_version: int,
        text_values: dict[str, str],
        idempotency_key: str,
    ) -> dict[str, Any]:
        existing = self.session.scalar(
            select(JobRecord).where(JobRecord.idempotency_key == idempotency_key)
        )
        if existing is not None:
            prior = json.loads(existing.request_json or "{}")
            if (
                prior.get("recording_id") != recording_id
                or prior.get("template_id") != template_id
                or prior.get("template_version") != template_version
                or prior.get("text_values") != text_values
            ):
                raise JobInputError(
                    "idempotency_conflict",
                    "This idempotency key was used with different inputs.",
                    409,
                )
            return self._detail(existing)

        recording = self.session.get(RecordingRecord, recording_id)
        if recording is None or recording.status != "READY" or not Path(recording.path).is_file():
            raise JobInputError(
                "recording_unavailable", "Choose a recording that is still available.", 404
            )
        template = self.session.get(TemplateRecord, template_id)
        if template is None:
            raise JobInputError("template_not_found", "Template was not found.", 404)
        version = self.session.scalar(
            select(TemplateVersionRecord).where(
                TemplateVersionRecord.template_id == template_id,
                TemplateVersionRecord.version == template_version,
            )
        )
        if version is None:
            raise JobInputError(
                "template_version_not_found", "Selected template version was not found.", 404
            )
        if recording.duration_ms is None or recording.duration_ms <= 0:
            raise JobInputError(
                "recording_duration_unavailable", "Recording duration could not be measured."
            )
        try:
            mapping = json.loads(version.mapping_json)
            package_path = Path(version.snapshot_path)
            manifest = json.loads((package_path / "manifest.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise JobInputError(
                "template_package_unavailable", "Saved template package is incomplete."
            ) from exc
        if manifest.get("state") != "captured_unverified":
            raise JobInputError(
                "template_not_apply_ready", "This template package is not eligible for editing."
            )
        required = {
            str(rule.get("slot_id"))
            for rule in mapping.get("variables", [])
            if rule.get("source") != "keep"
        }
        if set(text_values) != required:
            raise JobInputError(
                "text_values_mismatch", "Provide exactly one value for every configured text slot."
            )
        request = {
            "recording_id": recording.id,
            "template_id": template.id,
            "template_version": version.version,
            "text_values": text_values,
        }
        display_name = next(
            (
                value.splitlines()[0].strip()
                for rule in mapping.get("variables", [])
                if rule.get("source") != "keep"
                and (value := text_values.get(str(rule.get("slot_id")), "").strip())
            ),
            None,
        )
        now = datetime.now(UTC)
        record = JobRecord(
            status=JobStatus.QUEUED.value,
            source_path=recording.path,
            template_path=version.snapshot_path,
            request_json=json.dumps(request, ensure_ascii=False),
            idempotency_key=idempotency_key,
            progress=5,
            message="Creating an isolated CapCut project from the selected template.",
            created_at=now,
            updated_at=now,
        )
        self.session.add(record)
        self.session.flush()
        job_id = record.id
        draft_path: Path | None = None
        try:
            root = discover_drafts_root(settings)
            if not root:
                raise JobInputError(
                    "capcut_drafts_root_unavailable",
                    "CapCut project folder could not be located.",
                    503,
                )
            draft_path, draft_id, duration_us = create_editing_draft(
                package_path=package_path,
                drafts_root=Path(root),
                job_id=record.id,
                recording_path=Path(recording.path),
                source_duration_us=recording.duration_ms * 1000,
                mapping=mapping,
                text_values=text_values,
                name_prefix=settings.generated_draft_prefix,
                display_name=display_name,
            )
            register_draft(draft_path, draft_id, duration_us, display_name)
            record.status = JobStatus.WAITING_FOR_USER.value
            record.progress = 100
            record.draft_path = str(draft_path)
            record.output_path = None
            record.message = "CapCut project created. Open it in CapCut and review before exporting. Compatibility is not yet verified."
            template.last_used_at = now
            self.session.commit()
        except (DraftCloneError, CatalogError, JobInputError) as exc:
            self.session.rollback()
            if isinstance(exc, JobInputError):
                raise
            if draft_path is not None:
                shutil.rmtree(draft_path, ignore_errors=True)
            record = JobRecord(
                id=job_id,
                status=JobStatus.FAILED.value,
                source_path=recording.path,
                template_path=version.snapshot_path,
                request_json=json.dumps(request, ensure_ascii=False),
                idempotency_key=idempotency_key,
                progress=0,
                error=getattr(exc, "code", "capcut_project_creation_failed"),
                message=str(exc),
                created_at=now,
                updated_at=datetime.now(UTC),
            )
            self.session.add(record)
            self.session.commit()
        self.session.refresh(record)
        return self._detail(record)

    def verify_output(self, job_id: int, output_path: str) -> dict[str, Any]:
        record = self.session.get(JobRecord, job_id)
        if record is None:
            raise JobInputError("job_not_found", "Job was not found.", 404)
        if record.status != JobStatus.WAITING_FOR_USER.value:
            raise JobInputError(
                "job_not_waiting_for_export",
                "Only a job waiting for manual export can verify an output file.",
                409,
            )
        if not record.draft_path or not Path(record.draft_path).is_dir():
            raise JobInputError("draft_unavailable", "The generated CapCut draft is unavailable.", 409)
        try:
            meta = json.loads(
                (Path(record.draft_path) / "draft_meta_info.json").read_text(encoding="utf-8-sig")
            )
            target_duration_ms = round(float(meta["tm_duration"]) / 1000)
            if target_duration_ms <= 0:
                raise ValueError("duration must be positive")
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise JobInputError(
                "draft_duration_unavailable", "The generated draft duration could not be read.", 409
            ) from exc

        record.status = transition(
            JobStatus(record.status), JobStatus.VERIFYING_OUTPUT
        ).value
        record.progress = 95
        record.message = "Checking the exported MP4 with ffprobe."
        record.error = None
        self.session.commit()
        try:
            metadata = verify_export(output_path, target_duration_ms=target_duration_ms)
        except ExportVerificationError as exc:
            record.status = JobStatus.WAITING_FOR_USER.value
            record.progress = 90
            record.error = exc.code
            record.message = str(exc)
            self.session.commit()
            raise JobInputError(exc.code, str(exc)) from exc

        record.status = transition(
            JobStatus(record.status), JobStatus.COMPLETED, output_verified=True
        ).value
        record.progress = 100
        record.output_path = str(Path(output_path).expanduser().resolve())
        record.error = None
        record.message = (
            f"Export verified: {metadata['width']}x{metadata['height']}, "
            f"{metadata['duration_ms']} ms, audio present."
        )
        self.session.commit()
        self.session.refresh(record)
        return self._detail(record)
