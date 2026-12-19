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
    assert _folder_name(tmp_path, "a:b/c?", "fb") == "a_b_c_"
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
    new = r"E:" + chr(92) + "rec" + chr(92) + "new clip.mkv"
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


def test_driver_counts_projects_from_capcut_catalog(tmp_path: Path, monkeypatch):
    import json

    from app.integrations.capcut import ui_automation
    from app.integrations.capcut.ui_automation import CapCutUiaAutomation, ExportRequest

    # A renamed project: its folder meta still says "Day 465" but Home shows "Day 460".
    renamed = tmp_path / "Day 460"
    renamed.mkdir()
    (renamed / "draft_meta_info.json").write_text(json.dumps({"draft_name": "Day 465"}))
    ours = tmp_path / "Day 465 (2)"
    catalog = tmp_path / "root_meta_info.json"
    store = [
        {"draft_name": "Day 460", "draft_fold_path": str(renamed), "tm_draft_modified": 300},
        {
            "draft_name": "Day 465",
            "draft_fold_path": str(tmp_path / "Day 465"),
            "tm_draft_modified": 100,
        },
        {"draft_name": "Day 465 (2)", "draft_fold_path": str(ours), "tm_draft_modified": 200},
    ]
    catalog.write_text(json.dumps({"all_draft_store": store}), encoding="utf-8")
    monkeypatch.setattr(ui_automation, "default_catalog_path", lambda: catalog)
    request = ExportRequest(1, ours, "Day 465", tmp_path / "x.mp4", "1920x1080", 30, 60)
    assert CapCutUiaAutomation._expected_matches(request) == 2
    assert CapCutUiaAutomation._is_newest(request)


def test_wait_for_export_returns_new_finished_mp4(tmp_path: Path):
    from app.integrations.capcut.ui_automation import CapCutUiaAutomation

    (tmp_path / "Old.mp4").write_bytes(b"old")
    video = tmp_path / "Day 467.mp4"
    video.write_bytes(b"x" * 10)
    assert CapCutUiaAutomation._wait_for_export(tmp_path, {"Old.mp4"}, "Day 467", 10) == video


def test_wait_for_export_detects_capcut_renamed_file(tmp_path: Path):
    from app.integrations.capcut.ui_automation import CapCutUiaAutomation

    (tmp_path / "Day 470.mp4").write_bytes(b"old")
    renamed = tmp_path / "Day 470(1).mp4"
    renamed.write_bytes(b"x" * 10)
    result = CapCutUiaAutomation._wait_for_export(tmp_path, {"Day 470.mp4"}, "Day 470", 10)
    assert result == renamed


def test_wait_for_export_ignores_capcut_uuid_temp_file(tmp_path: Path):
    import threading
    import time

    from app.integrations.capcut.ui_automation import CapCutUiaAutomation

    temp = tmp_path / "9db7c7c3-e619-48fe-ad64-e1095d371c95.mp4"
    temp.write_bytes(b"x" * 10)

    def finish():
        time.sleep(5)
        temp.rename(tmp_path / "Day 472.mp4")

    threading.Thread(target=finish).start()
    result = CapCutUiaAutomation._wait_for_export(tmp_path, set(), "Day 472", 30)
    assert result == tmp_path / "Day 472.mp4"


def test_wait_for_export_times_out_while_capcut_temp_folder_exists(tmp_path: Path):
    import pytest

    from app.integrations.capcut.ui_automation import CapCutAutomationError, CapCutUiaAutomation

    (tmp_path / "Day 467.mp4").write_bytes(b"x")
    (tmp_path / "__capcut_export_temp_folder__").mkdir()
    with pytest.raises(CapCutAutomationError) as error:
        CapCutUiaAutomation._wait_for_export(tmp_path, set(), "Day 467", 2)
    assert error.value.code == "capcut_export_timeout"


def test_wait_for_export_stops_when_cancelled(tmp_path):
    import pytest

    from app.integrations.capcut.ui_automation import CapCutAutomationError, CapCutUiaAutomation

    with pytest.raises(CapCutAutomationError) as error:
        CapCutUiaAutomation._wait_for_export(tmp_path, set(), "Day 1", 30, lambda: True)
    assert error.value.code == "job_cancelled"


def test_job_error_retryable_depends_on_code():
    from app.models import JobRecord
    from app.services.jobs import JobService

    def detail(code):
        record = JobRecord(id=1, status="FAILED", progress=0, error=code, message="m")
        return JobService._detail(record)["error"]["retryable"]

    assert detail("capcut_export_timeout") is True
    assert detail("text_values_mismatch") is False
