"""Query job history and expose safe, job-scoped local artifact actions."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.jobs import JobStatus
from app.models import JobRecord, RecordingRecord, TemplateRecord


class ArtifactOpenError(ValueError):
    def __init__(self, code: str, detail: str, status_code: int) -> None:
        super().__init__(detail)
        self.code = code
        self.status_code = status_code


def open_with_shell(
    path: Path,
    *,
    platform_name: str | None = None,
    shell_opener=None,
) -> None:
    if (platform_name or sys.platform) != "win32":
        raise ArtifactOpenError(
            "open_path_unsupported", "Opening local artifacts is supported on Windows only.", 501
        )
    opener = shell_opener or getattr(os, "startfile", None)
    if opener is None:
        raise ArtifactOpenError(
            "open_path_unsupported", "Windows shell integration is unavailable.", 501
        )
    try:
        opener(str(path))
    except OSError as exc:
        raise ArtifactOpenError(
            "open_path_failed", "Windows could not open the selected artifact.", 503
        ) from exc


def _request_data(record: JobRecord) -> dict[str, Any]:
    try:
        value = json.loads(record.request_json or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def _text_values(request_data: dict[str, Any]) -> dict[str, str]:
    values = request_data.get("text_values", {})
    if not isinstance(values, dict):
        return {}
    return {key: value for key, value in values.items() if isinstance(key, str) and isinstance(value, str)}


def _display_context(session: Session, records: list[JobRecord]) -> tuple[dict[str, str], dict[str, str]]:
    source_paths = {record.source_path for record in records}
    recording_names = {
        record.path: record.file_name
        for record in session.scalars(
            select(RecordingRecord).where(RecordingRecord.path.in_(source_paths))
        ).all()
    } if source_paths else {}
    template_ids = {
        str(data["template_id"])
        for record in records
        if (data := _request_data(record)).get("template_id")
    }
    template_names = {
        record.id: record.name
        for record in session.scalars(
            select(TemplateRecord).where(TemplateRecord.id.in_(template_ids))
        ).all()
    } if template_ids else {}
    return recording_names, template_names


class JobLibraryService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_jobs(
        self, *, status: JobStatus | None, limit: int, offset: int
    ) -> dict[str, Any]:
        filters = [JobRecord.status == status.value] if status else []
        total = self.session.scalar(select(func.count()).select_from(JobRecord).where(*filters)) or 0
        records = self.session.scalars(
            select(JobRecord)
            .where(*filters)
            .order_by(JobRecord.created_at.desc(), JobRecord.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        recording_names, template_names = _display_context(self.session, records)
        items = []
        for record in records:
            request_data = _request_data(record)
            items.append(
                {
                    "id": record.id,
                    "status": record.status,
                    "progress": record.progress,
                    "message": record.message,
                    "recording_name": recording_names.get(record.source_path)
                    or Path(record.source_path).name,
                    "template_name": template_names.get(str(request_data.get("template_id"))),
                    "text_values": _text_values(request_data),
                    "source_path": record.source_path,
                    "draft_path": record.draft_path,
                    "candidate_path": record.candidate_path,
                    "output_path": record.output_path,
                    "cancel_requested": record.cancel_requested,
                    "error": record.error,
                    "created_at": record.created_at,
                    "updated_at": record.updated_at,
                }
            )
        grouped = self.session.execute(
            select(JobRecord.status, func.count(JobRecord.id)).group_by(JobRecord.status)
        ).all()
        counts = {job_status.value: 0 for job_status in JobStatus}
        counts.update({value: count for value, count in grouped})
        return {
            "status": "ready",
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
            "counts": counts,
        }

    def list_exports(self, *, limit: int, offset: int) -> dict[str, Any]:
        filters = [
            JobRecord.status == JobStatus.COMPLETED.value,
            JobRecord.output_path.is_not(None),
            JobRecord.output_path != "",
        ]
        total = self.session.scalar(select(func.count()).select_from(JobRecord).where(*filters)) or 0
        records = self.session.scalars(
            select(JobRecord)
            .where(*filters)
            .order_by(JobRecord.created_at.desc(), JobRecord.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        recording_names, template_names = _display_context(self.session, records)
        items = []
        for record in records:
            path = Path(record.output_path or "")
            try:
                size_bytes = path.stat().st_size if path.is_file() else None
            except OSError:
                size_bytes = None
            available = size_bytes is not None
            request_data = _request_data(record)
            items.append(
                {
                    "job_id": record.id,
                    "path": str(path),
                    "file_name": path.name,
                    "recording_name": recording_names.get(record.source_path)
                    or Path(record.source_path).name,
                    "template_name": template_names.get(str(request_data.get("template_id"))),
                    "text_values": _text_values(request_data),
                    "available": available,
                    "size_bytes": size_bytes,
                    "created_at": record.created_at,
                }
            )
        return {"status": "ready", "items": items, "total": total, "limit": limit, "offset": offset}

    def open_artifact(self, job_id: int, target: str) -> dict[str, str]:
        record = self.session.get(JobRecord, job_id)
        if record is None:
            raise ArtifactOpenError("job_not_found", "Job was not found.", 404)

        if target == "source":
            candidate = Path(record.source_path)
            expected = "file"
        elif target == "source_folder":
            candidate = Path(record.source_path).parent
            expected = "directory"
        elif target == "draft_folder":
            candidate = Path(record.draft_path) if record.draft_path else None
            expected = "directory"
        elif target in {"output", "output_folder"}:
            if record.status != JobStatus.COMPLETED.value or not record.output_path:
                raise ArtifactOpenError(
                    "verified_output_unavailable", "This job has no verified export.", 409
                )
            output = Path(record.output_path)
            if output.resolve() == Path(record.source_path).resolve():
                raise ArtifactOpenError(
                    "verified_output_unavailable", "The export path points to the source recording.", 409
                )
            candidate = output if target == "output" else output.parent
            expected = "file" if target == "output" else "directory"
        else:
            raise ArtifactOpenError("invalid_artifact_target", "Artifact target is not supported.", 422)

        exists = candidate is not None and (candidate.is_file() if expected == "file" else candidate.is_dir())
        if not exists:
            raise ArtifactOpenError(
                "artifact_unavailable", "The selected job artifact is missing.", 409
            )
        open_with_shell(candidate)
        return {"status": "opened", "target": target}
