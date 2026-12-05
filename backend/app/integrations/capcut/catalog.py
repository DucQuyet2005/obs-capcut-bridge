from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class CatalogError(ValueError):
    pass


def default_catalog_path() -> Path | None:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    return (
        Path(local_app_data)
        / "CapCut"
        / "User Data"
        / "Projects"
        / "com.lveditor.draft"
        / "root_meta_info.json"
    )


def register_draft(
    draft_path: Path, draft_id: str, duration_us: int, display_name: str | None = None
) -> Path:
    catalog_path = default_catalog_path()
    if catalog_path is None or not catalog_path.is_file():
        raise CatalogError("CapCut project catalog is unavailable.")
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError("CapCut project catalog could not be read.") from exc
    entries = catalog.get("all_draft_store")
    if not isinstance(entries, list):
        raise CatalogError("CapCut project catalog has an unsupported format.")
    if any(isinstance(item, dict) and item.get("draft_id") == draft_id for item in entries):
        raise CatalogError("The generated CapCut project ID already exists in the catalog.")

    now_us = int(datetime.now(UTC).timestamp() * 1_000_000)
    cover = draft_path / "draft_cover.jpg"
    entry: dict[str, Any] = {
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": str(cover),
        "draft_fold_path": str(draft_path),
        "draft_id": draft_id,
        "draft_is_ai_shorts": False,
        "draft_is_invisible": False,
        "draft_json_file": str(draft_path / "draft_content.json"),
        "draft_name": display_name or draft_path.name,
        "draft_new_version": "",
        "draft_root_path": str(draft_path.parent),
        "draft_timeline_materials_size": sum(
            item.stat().st_size for item in draft_path.rglob("*") if item.is_file()
        ),
        "draft_type": "",
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_modified": 0,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": duration_us,
    }
    entries.append(entry)
    temp_path: Path | None = None
    try:
        handle, temp_name = tempfile.mkstemp(
            prefix="root_meta_info-", suffix=".tmp", dir=catalog_path.parent
        )
        os.close(handle)
        temp_path = Path(temp_name)
        temp_path.write_text(
            json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        os.replace(temp_path, catalog_path)
    except OSError as exc:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise CatalogError("CapCut project catalog could not be updated.") from exc
    return catalog_path
