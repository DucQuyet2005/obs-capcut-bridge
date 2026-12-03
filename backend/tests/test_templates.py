import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database import SessionLocal
from app.main import app
from app.models import JobRecord, TemplateRecord, TemplateVersionRecord
from app.services.templates import TemplateInputError, TemplateService

FIXTURE = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample"


@pytest.fixture
def session() -> Session:
    with SessionLocal() as current:
        yield current


def _copy_draft(tmp_path: Path) -> Path:
    path = tmp_path / "draft"
    shutil.copytree(FIXTURE, path)
    (path / "draft_cover.jpg").write_bytes(b"synthetic cover")
    return path


def _tree_hash(path: Path) -> dict[str, str]:
    return {
        item.relative_to(path).as_posix(): hashlib.sha256(item.read_bytes()).hexdigest()
        for item in sorted(path.rglob("*"))
        if item.is_file()
    }


def test_import_refresh_mapping_delete_never_changes_source_and_versions_are_kept(
    session: Session, tmp_path: Path
) -> None:
    source = _copy_draft(tmp_path)
    before = _tree_hash(source)
    service = TemplateService(session)
    template = service.import_draft(source)
    same = service.import_draft(source)
    assert same.id == template.id
    assert _tree_hash(source) == before
    assert len(service.versions(template.id)) == 1

    service.update_mapping(template.id, {"title": {"pattern": "Day {day}"}})
    assert _tree_hash(source) == before
    original_snapshot = Path(service.versions(template.id)[0].snapshot_path) / "draft_content.json"
    original_snapshot_content = original_snapshot.read_bytes()
    (source / "draft_content.json").write_text(
        (source / "draft_content.json")
        .read_text(encoding="utf-8")
        .replace('"fps": 30', '"fps": 60'),
        encoding="utf-8",
    )
    changed_hash = _tree_hash(source)
    updated = service.refresh(template.id)
    assert _tree_hash(source) == changed_hash
    assert len(service.versions(template.id)) == 3
    assert original_snapshot.read_bytes() == original_snapshot_content
    assert service.version(updated.current_version_id).version == 3

    service.delete(template.id)
    assert _tree_hash(source) == changed_hash
    assert session.scalar(select(func.count()).select_from(TemplateRecord)) == 0
    assert session.scalar(select(func.count()).select_from(TemplateVersionRecord)) == 0
    assert session.scalar(select(func.count()).select_from(JobRecord)) == 0


def test_refresh_missing_source_and_mapping_unknown_key_rejected(
    session: Session, tmp_path: Path
) -> None:
    source = _copy_draft(tmp_path)
    service = TemplateService(session)
    template = service.import_draft(source)
    with pytest.raises(TemplateInputError) as error:
        service.update_mapping(template.id, {"unexpected": True})
    assert error.value.code == "invalid_mapping"
    shutil.rmtree(source)
    refreshed = service.refresh(template.id)
    assert refreshed.status == "missing_source"


def test_follow_latest_moves_to_newest_non_generated_folder_and_discovery_flags_empty(
    session: Session, tmp_path: Path
) -> None:
    drafts_root = tmp_path / "drafts"
    drafts_root.mkdir()
    first = _copy_draft(tmp_path)
    first.rename(drafts_root / first.name)
    generated = drafts_root / "OCCB-generated"
    shutil.copytree(FIXTURE, generated)
    (generated / "draft_meta_info.json").write_text(
        json.dumps({"draft_name": "Newest display name", "tm_duration": 100}), encoding="utf-8"
    )
    empty = drafts_root / "empty-project"
    empty.mkdir()
    (empty / "draft_content.json").write_text(json.dumps({"tracks": []}), encoding="utf-8")
    (empty / "draft_meta_info.json").write_text(
        json.dumps({"draft_name": "Empty", "tm_duration": 0}), encoding="utf-8"
    )
    config = Settings(
        _env_file=None,
        capcut_drafts_root=str(drafts_root),
        generated_draft_prefix="OCCB-",
        templates_storage_dir=str(tmp_path / "snapshots"),
    )
    service = TemplateService(session, config)
    candidates = service.discover()
    empty_candidate = next(item for item in candidates if item["name"] == "Empty")
    assert empty_candidate["empty"] is True
    assert empty_candidate["importable"] is False
    template = service.import_draft("", follow_latest=True)
    assert Path(template.source_path).name == "draft"

    newer = drafts_root / "newest-folder"
    shutil.copytree(FIXTURE, newer)
    (newer / "draft_meta_info.json").write_text(
        json.dumps({"draft_name": "OCCB misleading metadata", "tm_duration": 100}), encoding="utf-8"
    )
    os.utime(newer, None)
    assert Path(service.resolve_latest_draft()).name == "newest-folder"
    imported_newest = service.import_draft(newer)
    refreshed = service.refresh(template.id)
    assert refreshed.id == imported_newest.id
    assert refreshed.follow_latest is True
    assert Path(refreshed.source_path).name == "newest-folder"


@pytest.mark.parametrize(
    ("kind", "code"),
    [
        ("missing_content", "draft_content_missing"),
        ("traversal", "invalid_draft_path"),
        ("file", "draft_not_directory"),
    ],
)
def test_invalid_source_paths_have_stable_codes(
    session: Session, tmp_path: Path, kind: str, code: str
) -> None:
    if kind == "missing_content":
        path = tmp_path / "empty"
        path.mkdir()
    elif kind == "traversal":
        path = tmp_path / ".." / "escape"
    else:
        path = tmp_path / "file"
        path.write_text("x", encoding="utf-8")
    with pytest.raises(TemplateInputError) as error:
        TemplateService(session).import_draft(path)
    assert error.value.code == code


def test_templates_api_import_summary_cover_and_mapping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _copy_draft(tmp_path)
    monkeypatch.setattr(
        "app.services.templates.discover_capcut",
        lambda _: (_ for _ in ()).throw(PermissionError("synthetic inaccessible root")),
    )
    with TestClient(app) as client:
        imported = client.post("/api/v1/templates/import", json={"draft_path": str(source)})
        assert imported.status_code == 201
        payload = imported.json()
        assert payload["version"] == 1
        assert payload["status"] in {"ready", "needs_mapping", "incompatible"}
        assert payload["versions"][0]["created_at"].endswith(("Z", "+00:00"))
        assert client.get(payload["cover_url"]).status_code == 200
        bad = client.put(f"/api/v1/templates/{payload['id']}/mapping", json={"bad": True})
        status = client.get("/api/v1/capcut/status")
    assert bad.status_code == 422
    assert bad.json()["code"] == "invalid_mapping"
    assert status.status_code == 200
    assert status.json()["state"] == "unavailable"


def test_source_path_keeps_on_disk_case_and_matches_case_insensitively(tmp_path) -> None:
    import shutil
    from pathlib import Path

    from app.database import SessionLocal
    from app.services.templates import TemplateService

    fixture = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample"
    source = tmp_path / "Day 777"
    shutil.copytree(fixture, source)
    with SessionLocal() as session:
        service = TemplateService(session)
        first = service.import_draft(source)
        assert "Day 777" in first.source_path
        again = service.import_draft(str(source).upper())
        assert again.id == first.id
