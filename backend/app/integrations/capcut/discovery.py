import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from app.core.config import Settings, settings
from app.integrations.capcut.models import (
    CapCutDiscovery,
    DraftInfo,
    DraftListing,
)

_VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+\.\d+$")
_ROOT_META_RELATIVE = Path("CapCut/User Data/Projects/com.lveditor.draft/root_meta_info.json")


def _registry_executables() -> list[str]:
    try:
        import winreg
    except ImportError:
        return []

    found: list[str] = []
    locations = (
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
        ),
        (
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\App Paths\CapCut.exe",
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"Software\Microsoft\Windows\CurrentVersion\App Paths\CapCut.exe",
        ),
    )
    for hive, key_path in locations:
        try:
            with winreg.OpenKey(hive, key_path) as key:
                subkey_count = winreg.QueryInfoKey(key)[0]
                keys = (
                    [
                        winreg.OpenKey(key, winreg.EnumKey(key, index))
                        for index in range(subkey_count)
                    ]
                    if "\\Uninstall" in key_path
                    else [key]
                )
                for candidate in keys:
                    try:
                        values: dict[str, str] = {}
                        for index in range(winreg.QueryInfoKey(candidate)[1]):
                            name, value, _ = winreg.EnumValue(candidate, index)
                            if isinstance(value, str):
                                values[name.lower()] = value
                        if "\\Uninstall" in key_path:
                            display_name = values.get("displayname", "")
                            if "capcut" not in display_name.casefold():
                                continue
                            uninstall = values.get("displayicon", "") or values.get(
                                "installlocation", ""
                            )
                            candidate_path = uninstall.split(",", 1)[0].strip(' "')
                            if candidate_path and Path(candidate_path).is_dir():
                                candidate_path = str(Path(candidate_path) / "CapCut.exe")
                        else:
                            _, candidate_path, _ = winreg.QueryValueEx(candidate, None)
                        if candidate_path:
                            found.append(str(candidate_path))
                    except (OSError, TypeError, ValueError):
                        continue
                    finally:
                        if candidate is not key:
                            candidate.Close()
        except OSError:
            continue
    return found


def _running_executable() -> str | None:
    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                (
                    "Get-Process -Name CapCut -ErrorAction SilentlyContinue | "
                    "Select-Object -First 1 -ExpandProperty Path"
                ),
            ],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    path = result.stdout.strip()
    return path if result.returncode == 0 and path and Path(path).is_file() else None


def _running_window_handle(exe_path: str) -> int | None:
    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                (
                    "Get-Process -Name CapCut -ErrorAction SilentlyContinue | "
                    "Where-Object { $_.Path -eq $env:OCCB_CAPCUT_EXE_PATH -and "
                    "$_.MainWindowHandle -ne 0 } | "
                    "Select-Object -First 1 -ExpandProperty MainWindowHandle"
                ),
            ],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
            env={**os.environ, "OCCB_CAPCUT_EXE_PATH": exe_path},
        )
        handle = int(result.stdout.strip()) if result.returncode == 0 else 0
        return handle if handle > 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _common_executables() -> list[str]:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "CapCut"
        / "Apps"
        / "CapCut.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "CapCut" / "Apps" / "CapCut.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "CapCut"
        / "Apps"
        / "CapCut.exe",
    ]
    return [str(path) for path in candidates]


def _shortcut_executables() -> list[str]:
    if os.name != "nt":
        return []
    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                (
                    "$shell = New-Object -ComObject WScript.Shell; "
                    "$roots = @([Environment]::GetFolderPath('Programs'), "
                    "[Environment]::GetFolderPath('CommonPrograms')); "
                    "@(Get-ChildItem -LiteralPath $roots -Filter '*CapCut*.lnk' -Recurse "
                    "-ErrorAction SilentlyContinue | ForEach-Object { "
                    "$shell.CreateShortcut($_.FullName).TargetPath }) | ConvertTo-Json -Compress"
                ),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        paths = json.loads(result.stdout) if result.returncode == 0 else []
        if isinstance(paths, str):
            paths = [paths]
        return [path for path in paths if isinstance(path, str)] if isinstance(paths, list) else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def _installed_executable(candidate: str | None) -> str | None:
    if not candidate:
        return None
    path = Path(candidate)
    if path.name.casefold() != "capcut.exe":
        path = path.parent / "CapCut.exe"
    # The root executable is a launcher (version 1.0), not the installed UI version.
    try:
        versions = sorted(
            (
                folder
                for folder in path.parent.iterdir()
                if folder.is_dir() and _VERSION_PATTERN.fullmatch(folder.name)
            ),
            key=lambda folder: tuple(int(part) for part in folder.name.split(".")),
            reverse=True,
        )
    except OSError:
        versions = []
    for executable in [*(folder / "CapCut.exe" for folder in versions), path]:
        if executable.is_file():
            return str(executable)
    return None


def _exe_version(exe_path: str | None) -> str | None:
    if not exe_path:
        return None
    try:
        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "(Get-Item -LiteralPath $env:OCCB_CAPCUT_EXE_PATH).VersionInfo.ProductVersion",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            env={**os.environ, "OCCB_CAPCUT_EXE_PATH": exe_path},
        )
        version = result.stdout.strip()
        if result.returncode == 0 and version:
            return version
    except (OSError, subprocess.SubprocessError):
        pass
    for part in reversed(Path(exe_path).parents):
        if _VERSION_PATTERN.fullmatch(part.name):
            return part.name
    return None


def _exe_cache_file(config: Settings) -> Path | None:
    if config.capcut_exe_cache == "off":
        return None
    if config.capcut_exe_cache != "auto":
        return Path(config.capcut_exe_cache)
    return Path(config.templates_storage_dir).resolve().parent / "capcut_exe.cache"


def detect_capcut_exe(config: Settings = settings) -> str | None:
    configured = config.capcut_exe
    if configured and Path(configured).is_file():
        return _installed_executable(configured)
    # A path that worked once survives slow/failed lookups (e.g. PowerShell at logon).
    cache = _exe_cache_file(config)
    try:
        cached = _installed_executable(cache.read_text(encoding="utf-8").strip()) if cache else None
    except OSError:
        cached = None
    if cached:
        return cached
    for candidates in (
        _registry_executables,
        lambda: [_running_executable()],
        _common_executables,
        _shortcut_executables,
    ):
        for candidate in candidates():
            executable = _installed_executable(candidate)
            if executable:
                try:
                    if cache:
                        cache.write_text(executable, encoding="utf-8")
                except OSError:
                    pass
                return executable
    return None


def discover_drafts_root(config: Settings = settings) -> str | None:
    configured = config.capcut_drafts_root
    if configured:
        return str(Path(configured))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    catalog_dir = Path(local_app_data) / _ROOT_META_RELATIVE.parent
    root_meta = catalog_dir / "root_meta_info.json"
    try:
        payload = json.loads(root_meta.read_text(encoding="utf-8-sig"))
        # `root_path` is only CapCut's internal catalog dir; the user-chosen "Save to" folder
        # is recorded per project as `draft_root_path` in `all_draft_store`.
        store_roots = Counter(
            str(Path(entry["draft_root_path"]))
            for entry in payload.get("all_draft_store") or []
            if isinstance(entry, dict)
            and isinstance(entry.get("draft_root_path"), str)
            and entry["draft_root_path"].strip()
            and Path(entry["draft_root_path"]).is_dir()
        )
        if store_roots:
            return store_roots.most_common(1)[0][0]
        root_path = payload.get("root_path")
        if isinstance(root_path, str) and root_path.strip():
            return str(Path(root_path))
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return str(catalog_dir)


def _json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def list_drafts(root: str | Path | None) -> DraftListing:
    if root is None:
        return DraftListing("unavailable", None, reason="drafts_root_not_found")
    root_path = Path(root)
    if not root_path.is_dir():
        return DraftListing("unavailable", str(root_path), reason="drafts_root_missing")
    drafts: list[DraftInfo] = []
    try:
        children = list(root_path.iterdir())
    except OSError:
        return DraftListing("unavailable", str(root_path), reason="drafts_root_unreadable")
    for folder in children:
        try:
            if not folder.is_dir() or folder.name.casefold() == ".recycle_bin":
                continue
            content_path = folder / "draft_content.json"
            if not content_path.is_file():
                continue
            metadata = _json_object(folder / "draft_meta_info.json")
            content = _json_object(content_path)
            duration = metadata.get("tm_duration")
            tracks = content.get("tracks")
            has_video = isinstance(tracks, list) and any(
                isinstance(track, dict)
                and str(track.get("type", "")).casefold() == "video"
                and bool(track.get("segments"))
                for track in tracks
            )
            modified = folder.stat().st_mtime
            drafts.append(
                DraftInfo(
                    path=str(folder),
                    name=str(metadata.get("draft_name") or folder.name),
                    tm_duration=duration if isinstance(duration, (int, float)) else None,
                    cover=(
                        str(folder / str(metadata["draft_cover"]))
                        if metadata.get("draft_cover")
                        else (
                            str(folder / "draft_cover.jpg")
                            if (folder / "draft_cover.jpg").is_file()
                            else None
                        )
                    ),
                    modified_at=modified,
                    empty=duration == 0 or not has_video,
                )
            )
        except OSError:
            continue
    drafts.sort(key=lambda draft: draft.modified_at, reverse=True)
    return DraftListing("available", str(root_path), drafts)


def discover_capcut(config: Settings = settings) -> CapCutDiscovery:
    exe_path = detect_capcut_exe(config)
    root = discover_drafts_root(config)
    listing = list_drafts(root)
    running_path = _running_executable()
    running = running_path is not None
    available = exe_path is not None or bool(listing.drafts)
    reason = None if available else "capcut_and_drafts_unavailable"
    return CapCutDiscovery(
        state="available" if available else "unavailable",
        installed=exe_path is not None,
        exe_path=exe_path,
        version=_exe_version(exe_path),
        drafts_root=root,
        drafts_state=listing.state,
        draft_count=len(listing.drafts),
        running=running,
        reason=reason,
        drafts_reason=listing.reason,
    )


_PRESET_KINDS = ("Adjust", "Combination", "Text_V2")
_MAX_PRESET_ITEMS = 200


def discover_presets_dir(config: Settings = settings) -> str | None:
    if config.capcut_presets_dir:
        return str(Path(config.capcut_presets_dir))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    return str(Path(local_app_data) / "CapCut" / "User Data" / "Presets")


def list_presets(config: Settings = settings) -> dict[str, Any]:
    """List preset files saved by CapCut (Compound clip -> Save preset). Read-only.

    The on-disk preset format is unverified (no sample exists yet), so entries are
    reported with format "unknown" and are never parsed.
    """
    root = discover_presets_dir(config)
    if root is None or not Path(root).is_dir():
        return {"state": "unavailable", "root": root, "items": [], "reason": "presets_dir_missing"}
    items: list[dict[str, Any]] = []
    for kind in _PRESET_KINDS:
        base = Path(root) / kind
        if not base.is_dir():
            continue
        try:
            files = sorted(path for path in base.rglob("*") if path.is_file())
        except OSError:
            continue
        for path in files[:_MAX_PRESET_ITEMS]:
            try:
                stat = path.stat()
            except OSError:
                continue
            items.append(
                {
                    "kind": kind,
                    "name": path.name,
                    "path": str(path),
                    "size_bytes": stat.st_size,
                    "modified_at": stat.st_mtime,
                    "format": "unknown",
                }
            )
    return {"state": "available", "root": root, "items": items, "reason": None}
