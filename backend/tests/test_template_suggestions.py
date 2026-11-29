import hashlib
import json
import os
import shutil
import time
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.database import SessionLocal
from app.models import JobRecord, TemplateVersionRecord
from app.services.template_suggestions import TemplateSuggestionService
from app.services.templates import TemplateInputError, TemplateService

FIXTURE = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample"


def _config(root: Path, **extra) -> Settings:
    return Settings(
        capcut_drafts_root=str(root), draft_stable_seconds=0, generated_draft_prefix="OCCB-", **extra
    )


def _make_draft(root: Path, name: str, *, mutate=None, age: float = 60) -> Path:
    folder = root / name
    shutil.copytree(FIXTURE, folder)
    content_file = folder / "draft_content.json"
    content = json.loads(content_file.read_text(encoding="utf-8"))
    content["materials"]["texts"][0]["content"] = json.dumps({"text": f"{name} 7"})
    content["materials"]["videos"][0]["path"] = f"D:/media/{name}.mkv"
    if mutate:
        mutate(content)
    content_file.write_text(json.dumps(content), encoding="utf-8")
    stamp = time.time() - age
    os.utime(content_file, (stamp, stamp))
    return folder


def _tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _restyle(content: dict) -> None:
    content["tracks"][0]["segments"][0]["speed"] = 2.0


def test_same_style_projects_cluster_into_one_suggestion(tmp_path) -> None:
    for name in ("Alpha", "Beta", "Gamma"):
        _make_draft(tmp_path, name)
    before = _tree_hash(tmp_path)
    with SessionLocal() as session:
        service = TemplateSuggestionService(session, _config(tmp_path))
        result = service.scan()
        assert result["analyzed"] == 3
        suggestions = service.list()
        assert len(suggestions) == 1
        assert suggestions[0].kind == "new_style"
        assert suggestions[0].member_count == 3
        again = service.scan()
        assert again["analyzed"] == 0 and again["unchanged"] == 3
        assert len(service.list()) == 1
        assert session.scalar(select(func.count()).select_from(JobRecord)) == 0
    assert _tree_hash(tmp_path) == before


def test_accept_creates_default_template_and_stops_further_suggestions(tmp_path) -> None:
    _make_draft(tmp_path, "Alpha")
    _make_draft(tmp_path, "Beta")
    with SessionLocal() as session:
        service = TemplateSuggestionService(session, _config(tmp_path))
        service.scan()
        suggestion = service.list()[0]
        accepted = service.accept(suggestion.id, name="My style")
        assert accepted.status == "accepted"
        template = TemplateService(session, _config(tmp_path)).get(accepted.result_template_id)
        assert template.name == "My style" and template.is_default is True
        _make_draft(tmp_path, "Delta")
        service.scan()
        assert service.list() == []
        with pytest.raises(TemplateInputError) as error:
            service.accept(suggestion.id)
        assert error.value.code == "suggestion_not_pending"


def test_dismissed_fingerprint_stays_quiet_even_when_project_changes(tmp_path) -> None:
    draft = _make_draft(tmp_path, "Alpha")
    with SessionLocal() as session:
        service = TemplateSuggestionService(session, _config(tmp_path))
        service.scan()
        service.dismiss(service.list()[0].id)
        content_file = draft / "draft_content.json"
        content = json.loads(content_file.read_text(encoding="utf-8"))
        content["materials"]["texts"][0]["content"] = json.dumps({"text": "edited 9"})
        content_file.write_text(json.dumps(content), encoding="utf-8")
        stamp = time.time() - 120
        os.utime(content_file, (stamp, stamp))
        assert service.scan()["analyzed"] == 1
        assert service.list() == []
        assert len(service.list(status="dismissed")) == 1


def test_variant_style_proposes_new_version_without_overwriting(tmp_path) -> None:
    _make_draft(tmp_path, "Alpha")
    with SessionLocal() as session:
        config = _config(tmp_path)
        service = TemplateSuggestionService(session, config)
        service.scan()
        template_id = service.accept(service.list()[0].id).result_template_id
        old_hash = TemplateService(session, config).version(
            TemplateService(session, config).get(template_id).current_version_id
        ).content_hash
        variant = _make_draft(tmp_path, "Variant", mutate=_restyle)
        service.scan()
        suggestion = service.list()[0]
        assert suggestion.kind == "new_version"
        assert suggestion.matched_template_id == template_id
        assert suggestion.similarity >= 0.75
        service.accept(suggestion.id)
        versions = list(
            session.scalars(
                select(TemplateVersionRecord)
                .where(TemplateVersionRecord.template_id == template_id)
                .order_by(TemplateVersionRecord.version)
            )
        )
        assert [item.version for item in versions] == [1, 2]
        assert versions[0].content_hash == old_hash  # version 1 untouched
        assert versions[1].fingerprint != versions[0].fingerprint
        assert TemplateService(session, config).get(template_id).source_path.endswith("Variant")
        assert variant.exists()


def test_unstable_generated_and_empty_projects_are_not_analysed(tmp_path) -> None:
    _make_draft(tmp_path, "Fresh", age=0)
    _make_draft(tmp_path, "OCCB-generated")
    with SessionLocal() as session:
        service = TemplateSuggestionService(session, _config(tmp_path, ))
        service.config.draft_stable_seconds = 60
        result = service.scan()
        assert result["unstable"] == 1 and result["skipped"] >= 1
        assert service.list() == []


def test_unavailable_drafts_root_is_reported(tmp_path) -> None:
    with SessionLocal() as session:
        result = TemplateSuggestionService(session, _config(tmp_path / "missing")).scan()
        assert result["status"] == "unavailable"


def test_sources_are_never_modified_by_accept_dismiss_or_version(tmp_path) -> None:
    _make_draft(tmp_path, "Alpha")
    _make_draft(tmp_path, "Variant", mutate=_restyle)
    before = _tree_hash(tmp_path)
    with SessionLocal() as session:
        service = TemplateSuggestionService(session, _config(tmp_path))
        service.scan()
        for suggestion in service.list():
            service.accept(suggestion.id)
        service.scan()
    assert _tree_hash(tmp_path) == before


def test_near_identical_projects_join_one_cluster_and_library_changes_reevaluate(tmp_path) -> None:
    def many_items(content: dict) -> None:
        # a richer project so that a single odd token stays above the same-style threshold
        for index in range(12):
            content["materials"]["speeds"].append({"id": f"S{index}", "type": "speed", "speed": 1.0})
        content["tracks"][1]["segments"][0]["extra_material_refs"] = []

    def odd_token(content: dict) -> None:
        many_items(content)
        content["materials"]["texts"][0]["font_size"] = 14.0

    _make_draft(tmp_path, "Alpha", mutate=many_items)
    _make_draft(tmp_path, "Beta", mutate=odd_token)
    with SessionLocal() as session:
        service = TemplateSuggestionService(session, _config(tmp_path, same_style_threshold=0.8))
        service.scan()
        suggestions = service.list()
        assert len(suggestions) == 1 and suggestions[0].member_count == 2

        # a template that already covers the style merges the pending suggestion away
        TemplateService(session, _config(tmp_path)).import_draft(tmp_path / "Alpha")
        service.reevaluate()
        session.commit()
        assert service.list() == []
        assert len(service.list(status="merged")) == 1
