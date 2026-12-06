import json
import subprocess
from pathlib import Path

from app.core.config import Settings
from app.integrations.capcut import discovery


def _make_draft(root: Path, name: str, *, duration=100, video=True):
    folder = root / name
    folder.mkdir()
    (folder / "draft_content.json").write_text(
        json.dumps({"tracks": [{"type": "video", "segments": [{}]}] if video else []}),
        encoding="utf-8",
    )
    (folder / "draft_meta_info.json").write_text(
        json.dumps({"draft_name": name, "tm_duration": duration}), encoding="utf-8"
    )
    return folder


def test_discovery_order_prefers_configured_exe(tmp_path, monkeypatch):
    exe = tmp_path / "CapCut.exe"
    exe.touch()
    monkeypatch.setattr(discovery, "_registry_executables", list)
    monkeypatch.setattr(discovery, "_running_executable", lambda: None)
    monkeypatch.setattr(discovery, "_common_executables", list)
    assert discovery.detect_capcut_exe(Settings(_env_file=None, capcut_exe=str(exe))) == str(exe)


def test_registry_subprocess_and_common_fallbacks_are_checked(tmp_path, monkeypatch):
    exe = tmp_path / "CapCut.exe"
    exe.touch()
    monkeypatch.setattr(discovery, "_registry_executables", lambda: [str(exe)])
    monkeypatch.setattr(discovery, "_running_executable", lambda: None)
    monkeypatch.setattr(discovery, "_common_executables", list)
    assert discovery.detect_capcut_exe(Settings(_env_file=None)) == str(exe)
    monkeypatch.setattr(discovery, "_registry_executables", list)
    monkeypatch.setattr(discovery, "_running_executable", lambda: str(exe))
    assert discovery.detect_capcut_exe(Settings(_env_file=None)) == str(exe)

    monkeypatch.setattr(discovery, "_running_executable", lambda: None)
    monkeypatch.setattr(discovery, "_common_executables", lambda: [str(exe)])
    assert discovery.detect_capcut_exe(Settings(_env_file=None)) == str(exe)


def test_running_process_probe_uses_bounded_argument_list(tmp_path, monkeypatch):
    exe = tmp_path / "CapCut.exe"
    exe.touch()
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, stdout=f"{exe}\n", stderr="")

    monkeypatch.setattr(discovery.subprocess, "run", fake_run)
    assert discovery._running_executable() == str(exe)
    args, kwargs = calls[0]
    assert isinstance(args, list)
    assert "-Command" in args
    assert kwargs["timeout"] > 0
    assert "shell" not in kwargs


def test_drafts_root_reads_root_meta_or_falls_back(tmp_path, monkeypatch):
    local = tmp_path / "local"
    catalog = local / "CapCut/User Data/Projects/com.lveditor.draft"
    catalog.mkdir(parents=True)
    actual = tmp_path / "actual drafts"
    (catalog / "root_meta_info.json").write_text(json.dumps({"root_path": str(actual)}))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    assert discovery.discover_drafts_root(Settings(_env_file=None)) == str(actual)
    (catalog / "root_meta_info.json").write_text("invalid")
    assert discovery.discover_drafts_root(Settings(_env_file=None)) == str(catalog)


def test_list_drafts_ignores_nonprojects_and_marks_empty_sorted_newest(tmp_path):
    old = _make_draft(tmp_path, "old")
    empty = _make_draft(tmp_path, "empty", duration=0, video=False)
    new = _make_draft(tmp_path, "new")
    (tmp_path / ".recycle_bin").mkdir()
    (tmp_path / "ordinary-folder").mkdir()
    (tmp_path / "a-file").write_text("skip")
    old_time = 1000
    new_time = 2000
    import os

    os.utime(old, (old_time, old_time))
    os.utime(empty, (1500, 1500))
    os.utime(new, (new_time, new_time))
    listing = discovery.list_drafts(tmp_path)
    assert listing.state == "available"
    assert [draft.name for draft in listing.drafts] == ["new", "empty", "old"]
    assert listing.drafts[1].empty


def test_absent_drafts_reports_unavailable(tmp_path):
    listing = discovery.list_drafts(tmp_path / "missing")
    assert listing.state == "unavailable"
    assert listing.reason == "drafts_root_missing"


def test_discovery_reports_absent_capcut_and_drafts(tmp_path, monkeypatch):
    monkeypatch.setattr(discovery, "_shortcut_executables", list)
    monkeypatch.setattr(discovery, "_registry_executables", list)
    monkeypatch.setattr(discovery, "_running_executable", lambda: None)
    monkeypatch.setattr(discovery, "_common_executables", list)
    result = discovery.discover_capcut(
        Settings(_env_file=None, capcut_drafts_root=str(tmp_path / "missing"))
    )
    assert result.state == "unavailable"
    assert not result.installed
    assert result.drafts_state == "unavailable"


def test_shortcut_finds_moved_installation_and_uses_latest_ui_executable(tmp_path, monkeypatch):
    root = tmp_path / "moved install"
    root.mkdir()
    (root / "CapCut.exe").touch()
    for version in ("3.7.0.1358", "4.6.0.1754"):
        folder = root / version
        folder.mkdir()
        (folder / "CapCut.exe").touch()
    monkeypatch.setattr(discovery, "_registry_executables", lambda: [str(tmp_path / "uninst.exe")])
    monkeypatch.setattr(discovery, "_running_executable", lambda: None)
    monkeypatch.setattr(discovery, "_common_executables", list)
    monkeypatch.setattr(discovery, "_shortcut_executables", lambda: [str(root / "CapCut.exe")])

    assert discovery.detect_capcut_exe(Settings(_env_file=None)) == str(
        root / "4.6.0.1754" / "CapCut.exe"
    )


def test_registry_uninstaller_is_never_returned_as_capcut(tmp_path):
    uninstaller = tmp_path / "uninst.exe"
    uninstaller.touch()
    assert discovery._installed_executable(str(uninstaller)) is None


def test_window_handle_probe_filters_the_selected_installation(monkeypatch):
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, stdout="327956", stderr="")

    monkeypatch.setattr(discovery.subprocess, "run", fake_run)
    assert discovery._running_window_handle("E:/CapCut/CapCut.exe") == 327956
    assert "MainWindowHandle -ne 0" in calls[0][0][-1]
    assert calls[0][1]["env"]["OCCB_CAPCUT_EXE_PATH"] == "E:/CapCut/CapCut.exe"


def test_shortcut_probe_rejects_invalid_output(monkeypatch):
    monkeypatch.setattr(
        discovery.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 0, stdout="invalid", stderr=""),
    )
    assert discovery._shortcut_executables() == []


def test_drafts_root_prefers_draft_root_path_from_store(tmp_path, monkeypatch) -> None:
    import json

    from app.core.config import Settings
    from app.integrations.capcut.discovery import discover_drafts_root

    local = tmp_path / "local"
    catalog = local / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
    catalog.mkdir(parents=True)
    real = tmp_path / "Videos" / "CapCut Drafts"
    real.mkdir(parents=True)
    (catalog / "root_meta_info.json").write_text(
        json.dumps(
            {
                "root_path": str(catalog),
                "all_draft_store": [{"draft_root_path": str(real)}, {"draft_root_path": str(real)}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    assert discover_drafts_root(Settings(capcut_drafts_root=None)) == str(real)
