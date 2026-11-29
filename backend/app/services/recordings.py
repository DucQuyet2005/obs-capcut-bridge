import configparser
import os
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.integrations.media.probe import probe_video
from app.models import RecordingRecord

ACTIVE_FILE_GRACE_SECONDS = 5


class RecordingInputError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


class RecordingService:
    def __init__(self, session: Session, config: Settings = settings) -> None:
        self.session = session
        self.config = config

    def _extensions(self) -> set[str]:
        return {extension.lower() if extension.startswith(".") else f".{extension.lower()}"
                for extension in self.config.video_extensions}

    def _normalize(self, path: str | Path) -> Path:
        return Path(path).expanduser().resolve(strict=False)

    def _normalized_path(self, path: str | Path) -> str:
        # resolve() yields the on-disk spelling for existing files; keep it for display and compare
        # case-insensitively in queries (Windows paths).
        return str(self._normalize(path)).replace("\\", "/")

    def _validate(self, path: str | Path) -> tuple[Path, os.stat_result]:
        normalized = self._normalize(path)
        if not normalized.exists():
            raise RecordingInputError("file_not_found", "Recording file does not exist.")
        if not normalized.is_file():
            raise RecordingInputError("is_directory", "Recording path must be a file.")
        if normalized.suffix.lower() not in self._extensions():
            raise RecordingInputError("unsupported_extension", "Video file extension is not supported.")
        return normalized, normalized.stat()

    def register(self, path: str | Path, source: str = "manual") -> RecordingRecord:
        if source not in {"obs_event", "folder_scan", "manual"}:
            raise ValueError("Unsupported recording source")
        normalized, file_stat = self._validate(path)
        normalized_path = self._normalized_path(normalized)
        record = self.session.scalar(
            select(RecordingRecord).where(func.lower(RecordingRecord.path) == normalized_path.lower())
        )
        if record is not None:
            record.path = normalized_path
        metadata = probe_video(normalized, self.config)
        now = datetime.now(UTC)
        if record is None:
            record = RecordingRecord(
                path=normalized_path,
                file_name=normalized.name,
                source=source,
                discovered_at=now,
                created_at=now,
            )
            self.session.add(record)
        elif source == "obs_event" or record.source != "obs_event":
            record.source = source
        record.status = "READY"
        record.size_bytes = file_stat.st_size
        record.recorded_at = datetime.fromtimestamp(file_stat.st_mtime, UTC)
        record.duration_ms = metadata.get("duration_ms")
        record.width = metadata.get("width")
        record.height = metadata.get("height")
        record.fps = metadata.get("fps")
        record.probe_state = metadata["probe_state"]
        record.probe_error = metadata.get("probe_error")
        record.updated_at = now
        self.session.commit()
        self.session.refresh(record)
        return record

    @staticmethod
    def _profile_recording_dirs(parser: configparser.ConfigParser) -> list[str]:
        """Recording folders for the output mode the OBS profile actually uses.

        Simple mode records to [SimpleOutput] FilePath; Advanced mode to [AdvOut]
        RecFilePath (or FFFilePath when the recording type is a custom FFmpeg output).
        """
        mode = parser.get("Output", "Mode", fallback="Simple").strip().lower()
        if mode == "advanced":
            keys = [("AdvOut", "RecFilePath")]
            if parser.get("AdvOut", "RecType", fallback="Standard").strip().lower() == "ffmpeg":
                keys.append(("AdvOut", "FFFilePath"))
        else:
            keys = [("SimpleOutput", "FilePath")]
        values = (parser.get(section, key, fallback="").strip() for section, key in keys)
        return [value for value in values if value]

    def default_directories(self) -> list[Path]:
        candidates: list[Path] = [Path(directory).expanduser() for directory in self.config.recording_dirs]
        appdata = os.environ.get("APPDATA")
        if appdata:
            profiles = Path(appdata) / "obs-studio" / "basic" / "profiles"
            for ini_path in profiles.glob("*/basic.ini"):
                parser = configparser.ConfigParser(interpolation=None)
                try:
                    with ini_path.open("r", encoding="utf-8-sig") as ini_file:
                        parser.read_file(ini_file)
                except (OSError, configparser.Error):
                    continue
                for value in self._profile_recording_dirs(parser):
                    candidates.append(Path(os.path.expandvars(value)).expanduser())
        unique: dict[str, Path] = {}
        for candidate in candidates:
            resolved = candidate.resolve(strict=False)
            unique[resolved.as_posix().casefold()] = resolved
        return list(unique.values())

    def scan(self, directories: list[str | Path] | None = None) -> dict[str, int]:
        scan_dirs = [Path(directory).expanduser() for directory in directories] if directories is not None else self.default_directories()
        result = {"added": 0, "updated": 0, "skipped": 0}
        now = time.time()
        for directory in scan_dirs:
            directory = directory.resolve(strict=False)
            if not directory.is_dir():
                result["skipped"] += 1
                continue
            paths: list[Path] = []
            try:
                for child in directory.iterdir():
                    if child.is_dir():
                        try:
                            paths.extend(grandchild for grandchild in child.iterdir() if grandchild.is_file())
                        except OSError:
                            result["skipped"] += 1
                    else:
                        paths.append(child)
            except OSError:
                result["skipped"] += 1
                continue
            for child in paths:
                if child.is_dir():
                    continue
                if not child.is_file() or child.suffix.lower() not in self._extensions():
                    result["skipped"] += 1
                    continue
                try:
                    if now - child.stat().st_mtime < ACTIVE_FILE_GRACE_SECONDS:
                        result["skipped"] += 1
                        continue
                    prior = self.session.scalar(
                        select(RecordingRecord.id).where(
                            func.lower(RecordingRecord.path) == self._normalized_path(child).lower()
                        )
                    )
                    self.register(child, "folder_scan")
                    result["updated" if prior is not None else "added"] += 1
                except (OSError, RecordingInputError):
                    result["skipped"] += 1
        self.mark_missing()
        return result

    def mark_missing(self) -> None:
        records = self.session.scalars(
            select(RecordingRecord).where(RecordingRecord.status != "MISSING")
        ).all()
        changed = False
        for record in records:
            if not Path(record.path).is_file():
                record.status = "MISSING"
                record.updated_at = datetime.now(UTC)
                changed = True
        if changed:
            self.session.commit()

    def list(self, limit: int = 50) -> list[RecordingRecord]:
        self.mark_missing()
        return list(
            self.session.scalars(
                select(RecordingRecord)
                .order_by(RecordingRecord.recorded_at.desc(), RecordingRecord.id.desc())
                .limit(limit)
            ).all()
        )
