import json
import os
import shutil
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.main import app
from app.workers.draft_watcher import DraftWatcher

FIXTURE = Path(__file__).parent / "fixtures" / "capcut_draft" / "sample"


def _draft(root: Path, name: str) -> None:
    folder = root / name
    shutil.copytree(FIXTURE, folder)
    content_file = folder / "draft_content.json"
    content = json.loads(content_file.read_text(encoding="utf-8"))
    content["materials"]["texts"][0]["content"] = json.dumps({"text": f"{name} 1"})
    content_file.write_text(json.dumps(content), encoding="utf-8")
    (folder / "draft_cover.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    stamp = time.time() - 60
    os.utime(content_file, (stamp, stamp))


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setattr(settings, "capcut_drafts_root", str(root))
    monkeypatch.setattr(settings, "draft_stable_seconds", 0)


def test_suggestion_flow_over_http(tmp_path, monkeypatch) -> None:
    _draft(tmp_path, "Alpha")
    _draft(tmp_path, "Beta")
    _use_root(monkeypatch, tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/v1/template-suggestions").json()["items"] == []
        scan = client.post("/api/v1/template-suggestions/scan").json()
        assert scan["status"] == "ok" and scan["analyzed"] == 2
        items = client.get("/api/v1/template-suggestions").json()["items"]
        assert len(items) == 1 and items[0]["kind"] == "new_style" and items[0]["member_count"] == 2
        assert client.get(items[0]["cover_url"]).status_code == 200
        accepted = client.post(
            f"/api/v1/template-suggestions/{items[0]['id']}/accept",
            json={"name": "Saved style", "set_default": True},
        )
        assert accepted.status_code == 200 and accepted.json()["status"] == "accepted"
        templates = client.get("/api/v1/templates").json()["items"]
        assert len(templates) == 1 and templates[0]["is_default"] is True
        assert templates[0]["name"] == "Saved style" and templates[0]["fingerprint"]
        again = client.post(f"/api/v1/template-suggestions/{items[0]['id']}/accept", json={})
        assert again.status_code == 409 and again.json()["code"] == "suggestion_not_pending"
        assert client.post("/api/v1/template-suggestions/9999/dismiss").status_code == 404


def test_set_default_switches_and_dismiss_hides(tmp_path, monkeypatch) -> None:
    _draft(tmp_path, "Alpha")
    _use_root(monkeypatch, tmp_path)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/templates/import", json={"draft_path": str(tmp_path / "Alpha")}
        ).json()
        assert first["is_default"] is True
        second_dir = tmp_path / "Other"
        shutil.copytree(tmp_path / "Alpha", second_dir)
        second = client.post(
            "/api/v1/templates/import", json={"draft_path": str(second_dir)}
        ).json()
        assert second["is_default"] is False
        flipped = client.post(f"/api/v1/templates/{second['id']}/default").json()
        assert flipped["is_default"] is True
        listing = {
            item["id"]: item["is_default"]
            for item in client.get("/api/v1/templates").json()["items"]
        }
        assert listing == {first["id"]: False, second["id"]: True}
        assert client.post("/api/v1/templates/nope/default").status_code == 404


def test_legacy_mapping_is_upgraded_and_summary_has_no_hardcoded_policy(
    tmp_path, monkeypatch
) -> None:
    _draft(tmp_path, "Alpha")
    _use_root(monkeypatch, tmp_path)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/templates/import", json={"draft_path": str(tmp_path / "Alpha")}
        ).json()
        detail = client.get(f"/api/v1/templates/{created['id']}").json()
        mapping = detail["mapping"]
        assert mapping["variables"][0]["kind"] == "counter"
        assert mapping["variables"][0]["pattern"].endswith("{n}")
        assert mapping["audio"][0]["policy"] == "trim"
        legacy = {
            "title": {"pattern": "Day {day}", "day_source": "manual"},
            "background_music": {"policy": "loop"},
        }
        saved = client.put(f"/api/v1/templates/{created['id']}/mapping", json=legacy)
        body = saved.json()
        assert saved.status_code == 200, body
        assert body["mapping"]["variables"][0] == {
            "slot_id": None,
            "label": None,
            "kind": "counter",
            "pattern": "Day {n}",
            "source": "manual",
            "keep_other_lines": True,
            "max_chars": None,
        }
        assert body["analysis_summary"]["music_policy"] == "loop"


def test_presets_are_listed_without_being_parsed(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "capcut_presets_dir", str(tmp_path / "missing"))
    with TestClient(app) as client:
        assert client.get("/api/v1/capcut/presets").json()["state"] == "unavailable"
        combo = tmp_path / "Presets" / "Combination" / "Presets"
        combo.mkdir(parents=True)
        (combo / "my_preset.bin").write_bytes(b"opaque")
        monkeypatch.setattr(settings, "capcut_presets_dir", str(tmp_path / "Presets"))
        body = client.get("/api/v1/capcut/presets").json()
        assert body["state"] == "available"
        assert body["items"][0]["format"] == "unknown" and body["items"][0]["kind"] == "Combination"


def test_watcher_scans_survives_errors_and_can_be_disabled(tmp_path) -> None:
    _draft(tmp_path, "Alpha")
    config = Settings(
        capcut_drafts_root=str(tmp_path), draft_stable_seconds=0, draft_watch_seconds=0.05
    )
    watcher = DraftWatcher(config)
    watcher.start()
    deadline = time.time() + 5
    while watcher.status()["last_scan_at"] is None and time.time() < deadline:
        time.sleep(0.02)
    watcher.stop()
    assert watcher.status()["last_result"]["status"] == "ok"

    def broken_session():
        raise RuntimeError("database offline")

    failing = DraftWatcher(config, session_factory=broken_session)
    assert failing.scan_once() == {"status": "error"}
    assert failing.status()["last_error"] == "RuntimeError"

    disabled = DraftWatcher(Settings(draft_watch_seconds=0))
    disabled.start()
    assert disabled.status()["running"] is False
