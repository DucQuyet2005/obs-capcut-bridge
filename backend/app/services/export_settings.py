"""Persistent export folder and per-job destination selection."""

from pathlib import Path
from tempfile import TemporaryFile

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.integrations.capcut.ui_automation import _safe_filename
from app.models import ApplicationSettingRecord, JobRecord


class ExportFolderError(ValueError):
    pass


def validate_export_folder(value: str) -> Path:
    try:
        path = Path(value.strip()).expanduser()
        if not value.strip() or not path.is_absolute():
            raise ExportFolderError("Choose an absolute path to an existing export folder.")
        path = path.resolve()
        if not path.is_dir():
            raise ExportFolderError("The export folder does not exist. Choose an existing folder.")
        with TemporaryFile(dir=path) as probe:
            probe.write(b"export folder access check")
            probe.flush()
    except (OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, ExportFolderError):
            raise
        raise ExportFolderError(
            "Cannot write to this export folder. Choose another folder."
        ) from exc
    return path


def get_export_folder(session: Session) -> str:
    record = session.get(ApplicationSettingRecord, "export_folder")
    return record.value if record else str(Path(settings.capcut_output_dir).expanduser().resolve())


def save_export_folder(session: Session, value: str) -> str:
    path = str(validate_export_folder(value))
    record = session.get(ApplicationSettingRecord, "export_folder")
    if record is None:
        session.add(ApplicationSettingRecord(key="export_folder", value=path))
    else:
        record.value = path
    session.commit()
    return path


def allocate_export_path(session: Session, job_id: int, title: str) -> Path:
    folder = get_export_folder(session)
    # The built-in storage directory may not exist before the first export.
    if session.get(ApplicationSettingRecord, "export_folder") is None:
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ExportFolderError("Cannot create the default export folder.") from exc
    root = validate_export_folder(folder)
    # Abandoned jobs (failed, cancelled, waiting for a manual export) keep no claim
    # on a name; an existing file still blocks it below.
    abandoned = ("FAILED", "CANCELLED", "WAITING_FOR_USER")
    reserved = {
        str(Path(value).resolve()).casefold()
        for candidate_path, output_path, status in session.execute(
            select(JobRecord.candidate_path, JobRecord.output_path, JobRecord.status)
        )
        for value in (output_path, None if status in abandoned else candidate_path)
        if value
    }
    stem = _safe_filename(title)
    candidate = root / f"{stem}.mp4"
    counter = 0
    while candidate.exists() or str(candidate).casefold() in reserved:
        counter += 1
        suffix = f"-{job_id:06d}" if counter == 1 else f"-{job_id:06d}-{counter}"
        candidate = root / f"{stem}{suffix}.mp4"
    return candidate
