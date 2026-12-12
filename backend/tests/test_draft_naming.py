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


def test_relink_updates_meta_and_tmp_files(tmp_path: Path):
    import json

    from app.integrations.capcut.draft_cloner import _relink_media

    old = "E:/rec/old clip.mkv"
    new = r'E:'+chr(92)+'rec'+chr(92)+'new clip.mkv'
    meta = {
        "draft_materials": [
            {
                "type": 0,
                "value": [
                    {
                        "file_Path": old,
                        "extra_info": "old clip.mkv",
                        "duration": 1,
                        "roughcut_time_range": {"duration": 1, "start": 0},
                    }
                ],
            }
        ]
    }
    (tmp_path / "template-2.tmp").write_text(json.dumps({"p": old}), encoding="utf-8")
    _relink_media(meta, tmp_path, old, new, 99)
    item = meta["draft_materials"][0]["value"][0]
    assert item["file_Path"] == "E:/rec/new clip.mkv"
    assert item["extra_info"] == "new clip.mkv"
    assert item["duration"] == 99 and item["roughcut_time_range"]["duration"] == 99
    assert "old clip" not in (tmp_path / "template-2.tmp").read_text(encoding="utf-8")


def test_driver_picks_newest_matching_draft(tmp_path: Path):
    import json
    import os

    from app.integrations.capcut.ui_automation import CapCutUiaAutomation, ExportRequest

    def make(name: str, folder: str, mtime: int) -> Path:
        path = tmp_path / folder
        path.mkdir()
        meta = path / "draft_meta_info.json"
        meta.write_text(json.dumps({"draft_name": name}), encoding="utf-8")
        os.utime(meta, (mtime, mtime))
        return path

    make("Day 465", "Day 465", 100)
    ours = make("Day 465 (2)", "Day 465 (2)", 200)
    make("Other", "Other", 300)
    request = ExportRequest(1, ours, "Day 465", tmp_path / "x.mp4", "1920x1080", 30, 60)
    assert CapCutUiaAutomation._expected_matches(request) == 2
    assert CapCutUiaAutomation._is_newest(request)
