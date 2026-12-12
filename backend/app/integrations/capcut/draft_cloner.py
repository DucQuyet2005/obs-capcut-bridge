from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.integrations.capcut.timeline import TimelineApplyError, apply_mapping

GENERATED_MARKER = ".occb-generated"
_INVALID_NAME = re.compile(r'[<>:"/\\|?*]|[\x00-\x1f]')


def is_generated_draft(folder: Path, prefix: str = "") -> bool:
    """True for projects created by this tool (marker file, or legacy name prefix)."""
    if (folder / GENERATED_MARKER).exists():
        return True
    return bool(prefix) and folder.name.casefold().startswith(prefix.casefold())


def _folder_name(drafts_root: Path, display_name: str | None, fallback: str) -> str:
    base = _INVALID_NAME.sub("_", display_name or "").strip(" .")[:100].rstrip(" .")
    if not base:
        return fallback
    name, counter = base, 1
    while (drafts_root / name).exists():
        counter += 1
        name = f"{base} ({counter})"
    return name


def _main_video_path(content: dict[str, Any], mapping: dict[str, Any]) -> str | None:
    slot = str(mapping.get("main_video", {}).get("slot_id"))
    for item in content.get("materials", {}).get("videos", []):
        if isinstance(item, dict) and str(item.get("id")) == slot:
            return item.get("path") or None
    return None


def _relink_media(
    meta: dict[str, Any], folder: Path, old: str | None, new: str, duration_us: int
) -> None:
    """Point CapCut's own media lists at the new recording (else it shows 'Link media')."""
    if not old:
        return
    old_fwd, new_fwd = old.replace("\\", "/"), new.replace("\\", "/")
    old_name, new_name = Path(old_fwd).name, Path(new_fwd).name
    for group in meta.get("draft_materials") or []:
        for item in group.get("value") or [] if isinstance(group, dict) else []:
            if isinstance(item, dict) and str(item.get("file_Path", "")).replace("\\", "/") == old_fwd:
                item["file_Path"] = new_fwd
                item["extra_info"] = new_name
                item["duration"] = duration_us
                if isinstance(item.get("roughcut_time_range"), dict):
                    item["roughcut_time_range"]["duration"] = duration_us
    for tmp in folder.glob("*.tmp"):
        try:
            text = tmp.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        updated = text.replace(old_fwd, new_fwd).replace(old_name, new_name)
        if updated != text:
            tmp.write_text(updated, encoding="utf-8")


class DraftCloneError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


def create_editing_draft(
    *,
    package_path: Path,
    drafts_root: Path,
    job_id: int,
    recording_path: Path,
    source_duration_us: int,
    mapping: dict[str, Any],
    text_values: dict[str, str],
    name_prefix: str,
    display_name: str | None = None,
) -> tuple[Path, str, int]:
    """Build a new CapCut draft from a saved package without modifying either input."""
    if not package_path.is_dir() or not (package_path / "draft_content.json").is_file():
        raise DraftCloneError(
            "template_package_missing", "The selected template package is incomplete."
        )
    if not recording_path.is_file():
        raise DraftCloneError("recording_missing", "The selected recording is no longer available.")
    drafts_root.mkdir(parents=True, exist_ok=True)
    draft_id = str(uuid.uuid4()).upper()
    draft_name = _folder_name(
        drafts_root, display_name, f"{name_prefix}{job_id}-{draft_id[:8]}"
    )
    destination = drafts_root / draft_name
    if destination.exists():
        raise DraftCloneError(
            "draft_collision", "A generated CapCut project already uses this name."
        )
    staging = Path(tempfile.mkdtemp(prefix=f".occb-job-{job_id}-", dir=drafts_root))
    try:
        shutil.copytree(package_path, staging, dirs_exist_ok=True)
        content_path = staging / "draft_content.json"
        content = json.loads(content_path.read_text(encoding="utf-8-sig"))
        old_video = _main_video_path(content, mapping)
        new_video = str(recording_path.resolve())
        try:
            content, duration_us = apply_mapping(
                content,
                mapping,
                video_path=str(recording_path.resolve()),
                source_duration_us=source_duration_us,
                text_values=text_values,
            )
        except TimelineApplyError as exc:
            raise DraftCloneError(exc.code, str(exc)) from exc
        content["id"] = draft_id
        project_name = display_name or draft_name
        content["name"] = project_name
        content["path"] = str(destination)
        content["update_time"] = int(datetime.now(UTC).timestamp() * 1_000_000)
        content_path.write_text(
            json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )

        meta_path = staging / "draft_meta_info.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8-sig")) if meta_path.is_file() else {}
        meta.update(
            {
                "draft_id": draft_id,
                "draft_name": project_name,
                "draft_fold_path": str(destination),
                "draft_cover": str(destination / "draft_cover.jpg"),
                "draft_root_path": str(drafts_root.resolve()),
                "tm_duration": duration_us,
                "tm_draft_modified": int(datetime.now(UTC).timestamp() * 1_000_000),
            }
        )
        _relink_media(meta, staging, old_video, new_video, source_duration_us)
        (staging / "draft_content.json.bak").unlink(missing_ok=True)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (staging / GENERATED_MARKER).write_text(str(job_id), encoding="utf-8")
        os.replace(staging, destination)
        return destination, draft_id, duration_us
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
