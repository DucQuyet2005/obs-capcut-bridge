"""Fail-closed CapCut UI automation using named Windows UI Automation controls."""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings, settings
from app.integrations.capcut.catalog import default_catalog_path
from app.integrations.capcut.discovery import (
    _exe_version,
    _running_executable,
    _running_window_handle,
    detect_capcut_exe,
)


class CapCutAutomationError(RuntimeError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


@dataclass(frozen=True)
class ExportRequest:
    job_id: int
    draft_path: Path
    project_name: str
    output_path: Path
    resolution: str
    fps: float
    timeout_seconds: int


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    cleaned = cleaned[:120].rstrip(" .") or "CapCut Export"
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", cleaned.split(".")[0], re.IGNORECASE):
        cleaned = f"_{cleaned}"
    return cleaned


def build_output_path(
    job_id: int,
    project_name: str,
    export_mapping: dict[str, object],
    config: Settings = settings,
) -> Path:
    configured = export_mapping.get("output_dir")
    root = Path(str(configured)).expanduser() if configured else Path(config.capcut_output_dir)
    destination = root.resolve() / f"job-{job_id:06d}"
    return destination / f"{_safe_filename(project_name)}.mp4"


class CapCutUiaAutomation:
    """Automate only when exact project and export controls are exposed by UIA."""

    def __init__(self, config: Settings = settings) -> None:
        self.config = config

    def open_and_export(
        self,
        request: ExportRequest,
        *,
        set_project_opened: Callable[[], None],
        set_exporting: Callable[[], None],
        is_cancelled: Callable[[], bool],
    ) -> Path:
        if os.name != "nt":
            raise CapCutAutomationError(
                "capcut_ui_unsupported_platform", "CapCut desktop automation requires Windows."
            )
        exe_path = detect_capcut_exe(self.config)
        if not exe_path:
            raise CapCutAutomationError("capcut_not_found", "CapCut Desktop could not be located.")
        version = _exe_version(exe_path)
        if version not in self.config.capcut_supported_ui_versions:
            raise CapCutAutomationError(
                "capcut_ui_version_unsupported",
                f"CapCut UI version {version or 'unknown'} has no enabled automation profile.",
            )
        try:
            from pywinauto import Application
        except ImportError as exc:
            raise CapCutAutomationError(
                "capcut_ui_dependency_missing",
                "Install the optional Windows CapCut automation dependencies to enable export.",
            ) from exc

        app = self._connect_or_start(Application, exe_path)
        window = self._main_window(app)
        window = self._open_exact_project(window, request)
        if is_cancelled():
            raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
        set_project_opened()

        dialog = self._open_export_dialog(window, request.timeout_seconds)
        if request.output_path.exists():
            raise CapCutAutomationError(
                "export_destination_exists", "The job's export destination already contains a file."
            )
        staging = request.output_path.parent / f".occb-job-{request.job_id:06d}"
        staging.mkdir(parents=True, exist_ok=True)
        if any(staging.iterdir()):
            raise CapCutAutomationError(
                "export_staging_not_empty", "The job's export staging folder is not empty."
            )
        self._choose_folder(dialog, staging)
        self._choose_resolution(window, dialog, request.resolution)
        if is_cancelled():
            raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
        buttons = self._bottom_buttons(dialog)
        try:
            self._bring_to_front(dialog.handle)
            buttons[0].click_input()
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_start_failed", "CapCut could not start the export."
            ) from exc
        set_exporting()
        exported = self._wait_for_export(staging, request.timeout_seconds)
        os.replace(exported, request.output_path)
        with suppress(OSError):
            staging.rmdir()
        return request.output_path

    @staticmethod
    def _connect_or_start(application_type, exe_path: str):
        try:
            handle = _running_window_handle(exe_path)
            if handle:
                return application_type(backend="uia").connect(handle=handle, timeout=5)
            return application_type(backend="uia").connect(path=exe_path, timeout=5)
        except Exception:  # noqa: BLE001 - connection failures vary by pywinauto backend.
            running_path = _running_executable()
            if running_path:
                if Path(running_path).resolve() != Path(exe_path).resolve():
                    raise CapCutAutomationError(
                        "capcut_session_ambiguous",
                        "A different CapCut installation is open; it was left untouched.",
                    )
                raise CapCutAutomationError(
                    "capcut_window_unavailable",
                    "CapCut is running but its UIA window could not be attached.",
                )
            try:
                return application_type(backend="uia").start(
                    exe_path, work_dir=str(Path(exe_path).parent), timeout=30
                )
            except Exception as exc:
                raise CapCutAutomationError(
                    "capcut_launch_failed", "CapCut could not be opened for this job."
                ) from exc

    @classmethod
    def _main_window(cls, app):
        """Return CapCut's Home or editor window, closing start-up dialogs on the way."""
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                windows = app.windows()
            except Exception:  # noqa: BLE001 - windows may appear/disappear while starting.
                windows = []
            for window in windows:
                kind = cls._class_name(window)
                if "UpdateDialog" in kind:
                    with suppress(Exception):
                        window.close()
                elif ("HomePage" in kind or "MainWindow" in kind) and cls._descendants(window):
                    return window
            time.sleep(0.5)
        raise CapCutAutomationError(
            "capcut_window_unavailable", "The CapCut window could not be identified."
        )

    def _open_exact_project(self, window, request: ExportRequest):
        """Open the generated project from Home by filtering on its unique name."""
        if "MainWindow" in self._class_name(window):
            raise CapCutAutomationError(
                "capcut_session_ambiguous",
                "CapCut already has a project open; it was left untouched.",
            )
        edits = [c for c in self._descendants(window) if self._control_type(c) == "Edit"]
        if len(edits) != 1:
            raise CapCutAutomationError(
                "capcut_search_unavailable", "CapCut's Home search box could not be identified."
            )
        try:
            edits[0].iface_value.SetValue(request.project_name)
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_search_unavailable", "CapCut's Home search box rejected the project name."
            ) from exc
        expected = self._expected_matches(request)
        cards: list = []
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            time.sleep(0.5)
            cards = [
                c
                for c in self._descendants(window)
                if "HomePageOpenProjectItem" in self._class_name(c)
            ]
            if len(cards) == expected:
                break
        if expected == 0 or len(cards) != expected or not self._is_newest(request):
            raise CapCutAutomationError(
                "capcut_project_card_unavailable",
                "CapCut did not show exactly the generated project after filtering by its name.",
            )
        # Home lists newest first; the generated project is the newest match.
        cards.sort(key=lambda c: (c.element_info.rectangle.top, c.element_info.rectangle.left))
        try:
            self._bring_to_front(window.handle)
            cards[0].click_input()
        except CapCutAutomationError:
            raise
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_project_open_failed",
                "The generated CapCut project card could not be opened.",
            ) from exc
        return self._wait_for_editor(window)

    @classmethod
    def _wait_for_editor(cls, home):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            editor = cls._find_by_class(home, "MainWindow")
            if editor is not None:
                if any("Relink" in cls._class_name(c) for c in cls._descendants(editor)):
                    raise CapCutAutomationError(
                        "capcut_media_missing",
                        "CapCut reports the recording as missing (Link media dialog).",
                    )
                return editor
            time.sleep(0.5)
        raise CapCutAutomationError(
            "capcut_project_identity_unconfirmed",
            "CapCut did not open the generated project in time.",
        )

    @classmethod
    def _find_by_class(cls, window, fragment: str):
        try:
            from pywinauto import Desktop

            pid = window.process_id()
            for candidate in Desktop(backend="uia").windows():
                if candidate.process_id() == pid and fragment in cls._class_name(candidate):
                    return candidate
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return None
        return None

    @staticmethod
    def _catalog_matches(request: ExportRequest) -> list[tuple[Path, int]]:
        """Projects CapCut's Home lists for this name, read from CapCut's own catalog.

        Home shows ``root_meta_info.json`` names, which can differ from a folder's
        ``draft_meta_info.json`` (e.g. a project renamed in CapCut).
        """
        catalog = default_catalog_path()
        if catalog is None:
            raise OSError("CapCut catalog unavailable")
        try:
            entries = json.loads(catalog.read_text(encoding="utf-8-sig")).get("all_draft_store")
        except ValueError as exc:
            raise OSError("CapCut catalog unreadable") from exc
        query = request.project_name.casefold()
        found = []
        for entry in entries if isinstance(entries, list) else []:
            if not isinstance(entry, dict) or entry.get("draft_is_invisible"):
                continue
            if query in str(entry.get("draft_name", "")).casefold():
                found.append(
                    (
                        Path(str(entry.get("draft_fold_path", ""))),
                        int(entry.get("tm_draft_modified") or 0),
                    )
                )
        return found

    @classmethod
    def _expected_matches(cls, request: ExportRequest) -> int:
        try:
            return len(cls._catalog_matches(request))
        except OSError:
            return 0

    @classmethod
    def _is_newest(cls, request: ExportRequest) -> bool:
        try:
            newest = max(cls._catalog_matches(request), key=lambda item: item[1])[0]
            return newest.resolve() == request.draft_path.resolve()
        except (OSError, ValueError):
            return False

    # Export dialog (CapCut 4.6): a top-level "Export" window whose controls have no
    # names, so they are located by class and layout. The folder picker is a standard
    # Windows dialog and is driven by its named controls.
    _RESOLUTIONS = ("854x480", "1280x720", "1920x1080", "2560x1440", "3840x2160")

    @staticmethod
    def _bring_to_front(handle: int) -> None:
        import ctypes

        user32 = ctypes.windll.user32
        if user32.GetForegroundWindow() == handle:
            return
        user32.ShowWindow(handle, 6)  # minimise, then restore: lets us take the foreground
        time.sleep(0.4)
        user32.ShowWindow(handle, 9)
        user32.SetForegroundWindow(handle)
        time.sleep(0.8)
        if user32.GetForegroundWindow() != handle:
            raise CapCutAutomationError(
                "capcut_focus_unavailable", "CapCut could not be brought to the foreground."
            )

    @staticmethod
    def _top_window(pid: int, title: str, class_name: str | None = None) -> int | None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        found: list[int] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def visit(handle, _):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
            text = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(handle, text, 256)
            kind = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(handle, kind, 256)
            if (
                owner.value == pid
                and text.value == title
                and user32.IsWindowVisible(handle)
                and (class_name is None or kind.value == class_name)
            ):
                found.append(handle)
            return True

        user32.EnumWindows(visit, 0)
        return found[0] if len(found) == 1 else None

    def _wait_top_window(self, pid: int, title: str, seconds: float, class_name=None):
        from pywinauto import Desktop

        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            handle = self._top_window(pid, title, class_name)
            if handle:
                return Desktop(backend="uia").window(handle=handle)
            time.sleep(0.5)
        return None

    def _open_export_dialog(self, window, timeout_seconds: int):
        export_button = next(
            (c for c in self._descendants(window) if "ExportButton" in self._class_name(c)), None
        )
        if export_button is None:
            raise CapCutAutomationError(
                "capcut_export_control_unavailable", "CapCut's Export button was not found."
            )
        try:
            self._bring_to_front(window.handle)
            export_button.click_input()  # UIA Invoke is accepted but ignored by CapCut.
        except CapCutAutomationError:
            raise
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_control_failed", "CapCut's Export button could not be clicked."
            ) from exc
        dialog = self._wait_top_window(window.process_id(), "Export", min(timeout_seconds, 30))
        if dialog is None or len(self._bottom_buttons(dialog)) != 2:
            raise CapCutAutomationError(
                "capcut_export_dialog_unavailable", "CapCut's export dialog did not open."
            )
        return dialog

    def _bottom_buttons(self, dialog) -> list:
        """The dialog's Export and Cancel buttons, left to right."""
        bottom = dialog.element_info.rectangle.bottom
        buttons = [
            c
            for c in self._descendants(dialog)
            if "LVButton" in self._class_name(c) and bottom - c.element_info.rectangle.bottom < 60
        ]
        return sorted(buttons, key=lambda c: c.element_info.rectangle.left)

    def _choose_folder(self, dialog, folder: Path) -> None:
        controls = self._descendants(dialog)
        groups = [c for c in controls if "PanelSettingsGroup" in self._class_name(c)]
        if not groups:
            raise CapCutAutomationError(
                "capcut_export_folder_unavailable", "The export settings were not found."
            )
        first_group = min(c.element_info.rectangle.top for c in groups)
        pickers = [
            c
            for c in controls
            if "LVButton" in self._class_name(c) and c.element_info.rectangle.top < first_group
        ]
        if len(pickers) != 1:
            raise CapCutAutomationError(
                "capcut_export_folder_unavailable", "The export folder button was not found."
            )
        try:
            self._bring_to_front(dialog.handle)
            pickers[0].click_input()
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_folder_unavailable", "The export folder button could not be clicked."
            ) from exc
        picker = self._wait_top_window(
            dialog.process_id(), "Select exporting path", 15, class_name="#32770"
        )
        if picker is None:
            raise CapCutAutomationError(
                "capcut_export_folder_unavailable", "The export folder dialog did not open."
            )
        try:
            field = picker.child_window(auto_id="1152", control_type="Edit")
            field.set_edit_text(str(folder))
            if field.get_value().strip() != str(folder):
                raise RuntimeError("folder not accepted")
            picker.child_window(auto_id="1", control_type="Button").invoke()
        except Exception as exc:
            with suppress(Exception):
                picker.child_window(auto_id="2", control_type="Button").invoke()
            raise CapCutAutomationError(
                "capcut_export_folder_unavailable", "The export folder could not be set."
            ) from exc
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if not self._top_window(dialog.process_id(), "Select exporting path", "#32770"):
                return
            time.sleep(0.3)
        raise CapCutAutomationError(
            "capcut_export_folder_unavailable", "The export folder dialog did not accept the path."
        )

    def _choose_resolution(self, window, dialog, resolution: str) -> None:
        if resolution not in self._RESOLUTIONS:
            raise CapCutAutomationError(
                "capcut_export_resolution_unavailable",
                f"Export resolution {resolution} is not offered by CapCut.",
            )
        combos = sorted(
            (c for c in self._descendants(dialog) if "VEComboBox" in self._class_name(c)),
            key=lambda c: c.element_info.rectangle.top,
        )
        if not combos:
            raise CapCutAutomationError(
                "capcut_export_resolution_unavailable", "The resolution selector was not found."
            )
        try:
            self._bring_to_front(dialog.handle)
            combos[0].click_input()
            items: list = []
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and len(items) != len(self._RESOLUTIONS):
                time.sleep(0.4)
                popups = [
                    c
                    for root in (window, dialog)
                    for c in self._descendants(root)
                    if "LVPopupWindow" in self._class_name(c)
                ]
                items = sorted(
                    (
                        c
                        for popup in popups
                        for c in self._descendants(popup)
                        if self._control_type(c) == "Text"
                    ),
                    key=lambda c: c.element_info.rectangle.top,
                )
            if len(items) != len(self._RESOLUTIONS):
                raise RuntimeError("unexpected resolution list")
            items[self._RESOLUTIONS.index(resolution)].click_input()
            time.sleep(0.5)
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_resolution_unavailable", "The export resolution could not be set."
            ) from exc

    @staticmethod
    def _wait_for_export(staging: Path, timeout_seconds: int) -> Path:
        """Wait until CapCut leaves exactly one finished MP4 in the staging folder."""
        deadline = time.monotonic() + timeout_seconds
        previous: tuple[Path, int] | None = None
        stable = 0
        while time.monotonic() < deadline:
            time.sleep(1)
            busy = any(child.is_dir() for child in staging.iterdir())  # CapCut temp folder
            videos = [child for child in staging.glob("*.mp4") if child.is_file()]
            if busy or len(videos) != 1:
                previous, stable = None, 0
                continue
            try:
                current = (videos[0], videos[0].stat().st_size)
            except OSError:
                continue
            if current[1] > 0 and current == previous:
                stable += 1
                if stable >= 3:
                    return videos[0]
            else:
                stable = 0
            previous = current
        raise CapCutAutomationError(
            "capcut_export_timeout",
            "CapCut did not produce a finished MP4 before the export timeout.",
        )

    @staticmethod
    def _descendants(control):
        try:
            return control.descendants()
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return []

    @staticmethod
    def _control_name(control) -> str:
        try:
            return str(control.element_info.name or "")
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return ""

    @staticmethod
    def _control_type(control) -> str:
        try:
            return str(control.element_info.control_type or "")
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return ""

    @staticmethod
    def _class_name(control) -> str:
        try:
            return str(control.element_info.class_name or "")
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return ""

    @staticmethod
    def _window_title(window) -> str:
        try:
            return str(window.window_text() or "")
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return ""
