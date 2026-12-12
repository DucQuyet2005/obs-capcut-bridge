from pathlib import Path

from app.integrations.capcut.draft_cloner import (
    GENERATED_MARKER,
    _folder_name,
    is_generated_draft,
)


def test_folder_uses_typed_name_and_avoids_collisions(tmp_path: Path):
    assert _folder_name(tmp_path, "Day 465", "OCCB-1-x") == "Day 465"
    (tmp_path / "Day 465").mkdir()
    assert _folder_name(tmp_path, "Day 465", "OCCB-1-x") == "Day 465 (2)"


def test_folder_name_sanitizes_and_falls_back(tmp_path: Path):
    assert _folder_name(tmp_path, 'a:b/c?', "fb") == "a_b_c_"
    assert _folder_name(tmp_path, "  ..  ", "fb") == "fb"
    assert _folder_name(tmp_path, None, "fb") == "fb"


def test_marker_or_legacy_prefix_marks_generated(tmp_path: Path):
    marked = tmp_path / "Day 1"
    marked.mkdir()
    assert not is_generated_draft(marked)
    (marked / GENERATED_MARKER).write_text("1")
    assert is_generated_draft(marked)
    legacy = tmp_path / "OCCB-9-abc"
    legacy.mkdir()
    assert is_generated_draft(legacy, "OCCB-")
