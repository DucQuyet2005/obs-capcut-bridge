import json
import shutil
from pathlib import Path

import pytest

from app.core.config import Settings
from app.integrations.capcut.draft_reader import DraftReadError, analyze, load_draft

FIXTURE = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample"


def _settings() -> Settings:
    return Settings(_env_file=None)


def _data(tmp_path: Path, *, mutate_content=None, mutate_meta=None) -> Path:
    draft = tmp_path / "draft"
    shutil.copytree(FIXTURE, draft)
    content_path = draft / "draft_content.json"
    content = json.loads(content_path.read_text(encoding="utf-8"))
    meta_path = draft / "draft_meta_info.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if mutate_content:
        mutate_content(content)
    if mutate_meta:
        mutate_meta(meta)
    content_path.write_text(json.dumps(content), encoding="utf-8")
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    return draft


def test_fixture_analysis_identifies_video_title_music_and_retime(tmp_path):
    data = load_draft(FIXTURE)
    result = analyze(data, config=_settings())
    roles = {slot.role: slot for slot in result.slots}
    assert result.status == "ready"
    assert roles["main_video"].detail["speed"] == 30
    assert roles["main_video"].detail["source_duration_us"] == 651999990
    assert roles["main_video"].detail["duration_us"] == 21733333
    assert roles["title_text"].detail["pattern"] == "Day {day}"
    assert roles["title_text"].detail["day"] == 123
    assert roles["background_music"]
    assert result.canvas == {"width": 1920, "height": 1080, "ratio": "original"}
    assert result.fps == 30


def test_missing_video_is_incompatible(tmp_path):
    draft = _data(
        tmp_path,
        mutate_content=lambda content: content.update(
            tracks=[track for track in content["tracks"] if track["type"] != "video"],
            materials={**content["materials"], "videos": []},
        ),
    )
    result = analyze(load_draft(draft), config=_settings())
    assert result.status == "incompatible"
    assert "no_video_track" in {warning.code for warning in result.warnings}


def test_multiple_video_candidates_need_mapping(tmp_path):
    def add_candidate(content):
        content["materials"]["videos"].append(
            {"id": "video-2", "path": "synthetic-media/second.mkv", "category_name": "local"}
        )
        content["tracks"][0]["segments"].append(
            {"id": "segment-video-2", "material_id": "video-2", "target_timerange": {"start": 0, "duration": 100}}
        )

    result = analyze(load_draft(_data(tmp_path, mutate_content=add_candidate)), config=_settings())
    assert result.status == "needs_mapping"
    assert "multiple_video_candidates" in {warning.code for warning in result.warnings}
    assert "missing_media:overlay" in {warning.code for warning in result.warnings}


def test_unknown_format_warns_without_changing_ready_status(tmp_path):
    draft = _data(tmp_path, mutate_content=lambda content: content.update(new_version="999.0.0"))
    result = analyze(load_draft(draft), config=_settings())
    assert result.status == "ready"
    assert "unverified_format_version" in {warning.code for warning in result.warnings}


def test_cloud_template_without_local_video_needs_materialization(tmp_path):
    draft = _data(
        tmp_path,
        mutate_content=lambda content: content["materials"].update(videos=[]),
        mutate_meta=lambda meta: meta.update(draft_cloud_template_id="cloud-123"),
    )
    result = analyze(load_draft(draft), config=_settings())
    assert result.status == "needs_materialization"
    assert "cloud_template_not_materialized" in {warning.code for warning in result.warnings}


def test_load_accepts_utf8_bom_and_missing_meta(tmp_path):
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "draft_content.json").write_text("\ufeff{}", encoding="utf-8")
    assert load_draft(draft).meta == {}


def test_invalid_meta_json_raises_typed_error(tmp_path):
    (tmp_path / "draft_content.json").write_text("{}", encoding="utf-8")
    (tmp_path / "draft_meta_info.json").write_text("{bad", encoding="utf-8")
    with pytest.raises(DraftReadError) as exc_info:
        load_draft(tmp_path)
    assert exc_info.value.code == "invalid_draft_meta_json"


@pytest.mark.parametrize(
    ("raw", "code"),
    [("{bad", "invalid_draft_content_json"), ("[]", "invalid_draft_content_shape")],
)
def test_invalid_content_raises_typed_error(tmp_path, raw, code):
    (tmp_path / "draft_content.json").write_text(raw, encoding="utf-8")
    with pytest.raises(DraftReadError) as exc_info:
        load_draft(tmp_path)
    assert exc_info.value.code == code
