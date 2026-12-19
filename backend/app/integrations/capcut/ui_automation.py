"""Fail-closed CapCut UI automation using named Windows UI Automation controls."""

from __future__ import annotations

import json
import logging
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


def safe_filename(value: str) -> str:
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
    return destination / f"{safe_filename(project_name)}.mp4"


# CapCut writes "<uuid>.mp4" while rendering and renames it to the final name at the end.
_TEMP_EXPORT = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.mp4$", re.IGNORECASE
)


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

        arguments = (
            Application,
            exe_path,
            request,
            set_project_opened,
            set_exporting,
            is_cancelled,
        )
        if not _capcut_pids():
            # CapCut has no headless export, so it runs on a private invisible Windows
            # desktop: nothing it creates can ever appear on the user's screen.
            return _run_on_hidden_desktop(lambda desktop: self._run(*arguments, desktop=desktop))
        # The user's own CapCut session is already on the visible desktop; it cannot be
        # moved, so its windows are only kept transparent while the job drives it.
        with _Veil():
            return self._run(*arguments)

    def _run(
        self,
        application_type,
        exe_path,
        request,
        set_project_opened,
        set_exporting,
        is_cancelled,
        desktop=None,
    ):
        # Only a CapCut this job started may be closed afterwards; a session the user
        # already had open is left running (the editor opened by the job is closed).
        launched = not _capcut_pids()
        app = self._connect_or_start(application_type, exe_path, desktop)
        window = self._main_window(app)
        window = self._open_exact_project(window, request)
        try:
            output = self._export_open_project(
                window, request, set_project_opened, set_exporting, is_cancelled, launched
            )
            return output
        except BaseException:
            # The editor was opened by this job; leave CapCut on a clean slate so the
            # next job does not hit "CapCut already has a project open". The failure
            # still surfaces as WAITING_FOR_USER and the draft is untouched.
            if launched:
                self._close_capcut(window, seconds=30)
            else:
                self._close_editor(window)
            raise

    def _export_open_project(
        self, window, request, set_project_opened, set_exporting, is_cancelled, launched
    ):
        if is_cancelled():
            raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
        set_project_opened()

        dialog = self._open_export_dialog(window, request.timeout_seconds)
        # CapCut writes "<Name>.mp4" straight into the chosen folder; Name is prefilled
        # with the project name (the text typed in the dock).
        folder = request.output_path.parent
        folder.mkdir(parents=True, exist_ok=True)
        exported = folder / f"{safe_filename(request.project_name)}.mp4"
        for path in {exported, request.output_path}:
            if path.exists():
                raise CapCutAutomationError(
                    "export_destination_exists",
                    f"{path.name} already exists in the export folder; "
                    "rename or move it, then retry.",
                )
        self._choose_folder(dialog, folder)
        before = {p.name for p in folder.glob("*.mp4")}
        # Resolution/FPS stay as CapCut remembers them; ffprobe verifies them afterwards.
        if is_cancelled():
            raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
        buttons = self._bottom_buttons(dialog)
        try:
            _post_click(dialog.handle, buttons[0])
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_start_failed", "CapCut could not start the export."
            ) from exc
        set_exporting()
        produced = self._wait_for_export(
            folder, before, request.project_name, request.timeout_seconds, is_cancelled
        )
        # CapCut keeps the MP4 open (share panel); closing it releases the file.
        if launched:
            self._close_capcut(window)
        else:
            self._close_editor(window)
        if produced != request.output_path:
            self._move_when_released(produced, request.output_path)
        return request.output_path

    @staticmethod
    def _close_editor(window) -> None:
        """Close only the editor window, leaving the user's CapCut session on Home."""
        import ctypes

        with suppress(Exception):
            ctypes.windll.user32.PostMessageW(window.handle, 0x0010, 0, 0)  # WM_CLOSE

    @classmethod
    def _close_capcut(cls, window=None, seconds: float = 90) -> bool:
        """Close CapCut gracefully: the editor returns to Home, so keep closing until exit."""
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32

        def close_visible(pids: set[int]) -> None:
            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def visit(handle, _):
                owner = wintypes.DWORD()
                user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
                if owner.value in pids and user32.IsWindowVisible(handle):
                    user32.PostMessageW(handle, 0x0010, 0, 0)  # WM_CLOSE
                return True

            user32.EnumWindows(visit, 0)

        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            pids = _capcut_pids()
            if not pids:
                return True
            close_visible(pids)
            time.sleep(5)
        return not _capcut_pids()

    @staticmethod
    def _move_when_released(source: Path, destination: Path, seconds: float = 60) -> None:
        deadline = time.monotonic() + seconds
        while True:
            try:
                os.replace(source, destination)
                return
            except PermissionError as exc:
                if time.monotonic() >= deadline:
                    raise CapCutAutomationError(
                        "export_file_locked",
                        f"The exported MP4 is still in use; it was left at {source}.",
                    ) from exc
                time.sleep(1)

    @staticmethod
    def _connect_or_start(application_type, exe_path: str, desktop=None):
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
                if desktop is not None:
                    pid = desktop.launch(exe_path)
                else:
                    import subprocess

                    startup = subprocess.STARTUPINFO()
                    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    startup.wShowWindow = 4  # SW_SHOWNOACTIVATE: do not steal focus
                    pid = subprocess.Popen(
                        [exe_path], cwd=str(Path(exe_path).parent), startupinfo=startup
                    ).pid
                return application_type(backend="uia").connect(process=pid, timeout=30)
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
        _dismiss_popups(window.process_id())
        try:
            _post_click(window.handle, cards[0])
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
        # The editor window appears before its toolbar is built; on a cold start (first
        # run after boot) CapCut needs much longer, so wait for the Export button itself.
        export_button = None
        ready_by = time.monotonic() + max(timeout_seconds, 180)
        while export_button is None and time.monotonic() < ready_by:
            _dismiss_popups(window.process_id())
            export_button = next(
                (c for c in self._descendants(window) if "ExportButton" in self._class_name(c)),
                None,
            )
            if export_button is None:
                time.sleep(1)
        if export_button is not None:
            time.sleep(2)  # let the freshly built editor settle before clicking
        if export_button is None:
            raise CapCutAutomationError(
                "capcut_export_control_unavailable", "CapCut's Export button was not found."
            )
        pid = window.process_id()
        dialog = None
        deadline = time.monotonic() + min(timeout_seconds, 60)
        # Popups (e.g. "Version update") block the editor, and a Qt popup swallows the
        # first click while it closes, so dismiss blockers and click again until it opens.
        while dialog is None and time.monotonic() < deadline:
            _dismiss_popups(pid)
            try:
                _post_click(window.handle, export_button)  # UIA Invoke is ignored by CapCut.
            except Exception as exc:
                raise CapCutAutomationError(
                    "capcut_export_control_failed", "CapCut's Export button could not be clicked."
                ) from exc
            dialog = self._wait_top_window(pid, "Export", 4)
        for _ in range(20):  # the dialog's buttons appear shortly after the window
            if dialog is None or len(self._bottom_buttons(dialog)) == 2:
                break
            time.sleep(0.5)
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
            _post_click(dialog.handle, pickers[0])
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

    @staticmethod
    def _wait_for_export(
        folder: Path,
        before: set[str],
        project_name: str,
        timeout_seconds: int,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> Path:
        """Wait for the NEW MP4 CapCut writes into ``folder`` (stable size, temp folder gone).

        CapCut may rename the file ("Name(1).mp4") when it believes the name is taken, so
        the result is detected as a file that was not in the folder before the export.
        """
        temp = folder / "__capcut_export_temp_folder__"
        wanted = f"{safe_filename(project_name)}.mp4".casefold()
        deadline = time.monotonic() + timeout_seconds
        previous: tuple[str, int] | None = None
        stable = 0
        while time.monotonic() < deadline:
            time.sleep(1)
            if is_cancelled is not None and is_cancelled():
                raise CapCutAutomationError("job_cancelled", "Cancellation accepted during export.")
            current: tuple[str, int] | None = None
            try:
                if not temp.exists():
                    fresh = [
                        p
                        for p in folder.glob("*.mp4")
                        if p.is_file() and p.name not in before and not _TEMP_EXPORT.match(p.name)
                    ]
                    fresh.sort(key=lambda p: (p.name.casefold() != wanted, p.name))
                    if fresh:
                        current = (fresh[0].name, fresh[0].stat().st_size)
            except OSError:
                current = None
            if current is not None and current[1] > 0 and current == previous:
                stable += 1
                if stable >= 3:
                    return folder / current[0]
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


_OWN_TITLES = {"CapCut", "Export", "Select exporting path"}


def _dismiss_popups(pid: int) -> list[str]:
    """Close CapCut's own notice windows (e.g. "Version update") that block the editor."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    closed: list[str] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(handle, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        if owner.value != pid or not user32.IsWindowVisible(handle):
            return True
        text = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(handle, text, 256)
        kind = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(handle, kind, 256)
        if kind.value == "Qt622QWindowIcon" and text.value and text.value not in _OWN_TITLES:
            user32.PostMessageW(handle, 0x0010, 0, 0)  # WM_CLOSE == the popup's X button
            closed.append(text.value)
        return True

    user32.EnumWindows(visit, 0)
    if closed:
        time.sleep(1)
    return closed


def _post_click(handle: int, control) -> None:
    """Click a control by posting mouse messages to its window: no cursor, no focus."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    rect = control.element_info.rectangle
    point = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
    if not user32.ScreenToClient(handle, ctypes.byref(point)):
        raise OSError("window unavailable")
    position = (point.y << 16) | (point.x & 0xFFFF)
    for message, keys in ((0x0200, 0), (0x0201, 1), (0x0202, 0)):  # move, down, up
        user32.PostMessageW(handle, message, keys, position)
        time.sleep(0.05)


class _HiddenDesktop:
    """A private Windows desktop that is never displayed; CapCut is launched onto it."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._user32.CreateDesktopW.restype = wintypes.HANDLE
        self._user32.CreateDesktopW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
        ]
        self._user32.GetThreadDesktop.restype = wintypes.HANDLE
        self._user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
        self._user32.CloseDesktop.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._original = self._user32.GetThreadDesktop(self._kernel32.GetCurrentThreadId())
        self.name = f"occb_hidden_{os.getpid()}_{int(time.time())}"
        self._handle = self._user32.CreateDesktopW(self.name, None, None, 0, 0x10000000, None)
        if not self._handle or not self._user32.SetThreadDesktop(self._handle):
            raise OSError("A private desktop could not be created.")

    def launch(self, exe_path: str) -> int:
        import ctypes
        from ctypes import wintypes

        class StartupInfo(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("lpReserved", wintypes.LPWSTR),
                ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR),
                ("dwX", wintypes.DWORD),
                ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD),
                ("dwYSize", wintypes.DWORD),
                ("dwXCountChars", wintypes.DWORD),
                ("dwYCountChars", wintypes.DWORD),
                ("dwFillAttribute", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD),
                ("cbReserved2", wintypes.WORD),
                ("lpReserved2", ctypes.c_void_p),
                ("hStdInput", wintypes.HANDLE),
                ("hStdOutput", wintypes.HANDLE),
                ("hStdError", wintypes.HANDLE),
            ]

        class ProcessInfo(ctypes.Structure):
            _fields_ = [
                ("hProcess", wintypes.HANDLE),
                ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD),
                ("dwThreadId", wintypes.DWORD),
            ]

        startup = StartupInfo()
        startup.cb = ctypes.sizeof(startup)
        startup.lpDesktop = f"WinSta0\\{self.name}"
        info = ProcessInfo()
        if not self._kernel32.CreateProcessW(
            exe_path,
            None,
            None,
            None,
            False,
            0,
            None,
            str(Path(exe_path).parent),
            ctypes.byref(startup),
            ctypes.byref(info),
        ):
            raise OSError("CapCut could not be started on the private desktop.")
        self._kernel32.CloseHandle(info.hThread)
        self._kernel32.CloseHandle(info.hProcess)
        return int(info.dwProcessId)

    def close(self) -> None:
        # Nothing may stay behind on an invisible desktop: stop any leftover CapCut.
        for pid in _capcut_pids():
            _terminate(pid)
        self._user32.SetThreadDesktop(self._original)
        self._user32.CloseDesktop(self._handle)


def _terminate(pid: int) -> None:
    import ctypes

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
    if handle:
        kernel32.TerminateProcess(handle, 1)
        kernel32.CloseHandle(handle)


def _run_on_hidden_desktop(work):
    """Run ``work(desktop)`` on a fresh thread attached to a private invisible desktop.

    A thread can only switch desktop while it owns no windows or hooks, so a new thread
    is used instead of the pooled worker thread.
    """
    import threading

    outcome: dict[str, object] = {}

    def target() -> None:
        desktop = None
        singletons = None
        saved = None
        try:
            try:
                desktop = _HiddenDesktop()
            except OSError as exc:
                raise CapCutAutomationError(
                    "capcut_launch_failed", "CapCut could not be opened in the background."
                ) from exc
            # pywinauto keeps one process-wide UIA client bound to the desktop it was
            # created on; this thread needs its own, created after the desktop switch.
            from pywinauto import uia_defines

            singletons = type(uia_defines.IUIA)._instances
            saved = singletons.pop(uia_defines.IUIA, None)
            outcome["value"] = work(desktop)
        except BaseException as exc:
            if not isinstance(exc, CapCutAutomationError):
                logging.getLogger(__name__).exception("CapCut automation failed")
            outcome["error"] = exc
        finally:
            if singletons is not None:
                singletons.pop(uia_defines.IUIA, None)
                if saved is not None:
                    singletons[uia_defines.IUIA] = saved
            if desktop is not None:
                with suppress(Exception):
                    desktop.close()

    thread = threading.Thread(target=target, name="capcut-hidden-desktop", daemon=True)
    thread.start()
    thread.join()
    if "error" in outcome:
        error = outcome["error"]
        raise error  # type: ignore[misc]
    return outcome["value"]


class _Veil:
    """Keep every CapCut window invisible while a job drives it.

    CapCut has no headless export, so its windows must exist. A WinEvent hook makes
    each CapCut top-level window fully transparent and click-through the moment it is
    created (before it is first shown), sends it to the bottom, and hands the
    foreground back if CapCut takes it. A slow poll backs the hook up. On exit the
    surviving windows (only after a failure) are restored behind other windows.
    """

    _CREATE, _SHOW, _FOREGROUND = 0x8000, 0x8002, 0x0003

    def __init__(self) -> None:
        import threading

        self._stop = threading.Event()
        self._ready = threading.Event()
        self._seen: set[int] = set()
        self.error: Exception | None = None
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def __enter__(self):
        self._thread.start()
        self._ready.wait(2)
        return self

    def __exit__(self, *_):
        import ctypes

        self._stop.set()
        self._thread.join(timeout=2)
        user32 = ctypes.windll.user32
        user32.GetWindowLongW.restype = ctypes.c_long
        for handle in self._seen:
            if user32.IsWindow(handle):
                # Undo click-through/no-activate so a surviving window is usable again.
                style = user32.GetWindowLongW(handle, -20)
                user32.SetWindowLongW(handle, -20, style & ~(0x00000020 | 0x08000000))
                user32.SetLayeredWindowAttributes(handle, 0, 255, 2)
        return False

    def _loop(self) -> None:
        import ctypes
        import threading
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.GetWindowLongW.restype = ctypes.c_long
        pids = _capcut_pids()
        foreground = user32.GetForegroundWindow()

        def owner(handle) -> int:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            return pid.value

        others: set[int] = set()  # cache: system-wide hooks fire for every process

        def is_capcut(pid: int) -> bool:
            if pid in pids:
                return True
            if pid in others:
                return False
            if _process_name(pid) == "capcut.exe":
                pids.add(pid)
                return True
            others.add(pid)
            return False

        def apply(handle) -> None:
            # Cross-process style changes are synchronous: a busy (starting) CapCut
            # would block the hook thread, so each window is handled on its own thread.
            try:
                style = user32.GetWindowLongW(handle, -20)
                # WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
                user32.SetWindowLongW(handle, -20, style | 0x00080000 | 0x00000020 | 0x08000000)
                user32.SetLayeredWindowAttributes(handle, 0, 0, 2)  # alpha 0
                user32.SetWindowPos(handle, 1, 0, 0, 0, 0, 0x4013)  # bottom, async, no activate
            except Exception as exc:  # noqa: BLE001 - never break the veil.
                self.error = exc

        def hide(handle) -> None:
            if handle in self._seen or user32.GetWindowLongW(handle, -16) & 0x40000000:  # WS_CHILD
                return
            self._seen.add(handle)
            threading.Thread(target=apply, args=(handle,), daemon=True).start()

        Proc = ctypes.WINFUNCTYPE(
            None,
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.HWND,
            wintypes.LONG,
            wintypes.LONG,
            wintypes.DWORD,
            wintypes.DWORD,
        )

        @Proc
        def on_event(_hook, event, handle, id_object, id_child, _thread, _time):
            nonlocal foreground
            if not handle or id_object != 0 or id_child != 0:
                return
            capcut = is_capcut(owner(handle))
            if event == self._FOREGROUND:
                if capcut and foreground and user32.IsWindow(foreground):
                    user32.SetForegroundWindow(foreground)  # give focus back to the user
                elif not capcut:
                    foreground = handle
            if capcut:
                hide(handle)

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def visit(handle, _):
            if user32.IsWindowVisible(handle) and is_capcut(owner(handle)):
                hide(handle)
            return True

        hooks = [
            user32.SetWinEventHook(self._CREATE, self._SHOW, 0, on_event, 0, 0, 0),
            user32.SetWinEventHook(self._FOREGROUND, self._FOREGROUND, 0, on_event, 0, 0, 0),
        ]
        user32.EnumWindows(visit, 0)
        self._ready.set()
        message = wintypes.MSG()
        last_poll = time.monotonic()
        try:
            while not self._stop.is_set():
                user32.MsgWaitForMultipleObjects(0, None, False, 50, 0x04FF)  # QS_ALLINPUT
                while user32.PeekMessageW(ctypes.byref(message), 0, 0, 0, 1):  # PM_REMOVE
                    user32.TranslateMessage(ctypes.byref(message))
                    user32.DispatchMessageW(ctypes.byref(message))
                if time.monotonic() - last_poll > 0.5:
                    user32.EnumWindows(visit, 0)
                    last_poll = time.monotonic()
        finally:
            for hook in hooks:
                if hook:
                    user32.UnhookWinEvent(hook)


def _process_name(pid: int) -> str:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return Path(buffer.value).name.casefold()
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _capcut_pids() -> set[int]:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.windll.kernel32
    snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)

    class Entry(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD),
            ("usage", wintypes.DWORD),
            ("pid", wintypes.DWORD),
            ("heap", ctypes.c_void_p),
            ("module", wintypes.DWORD),
            ("threads", wintypes.DWORD),
            ("parent", wintypes.DWORD),
            ("priority", ctypes.c_long),
            ("flags", wintypes.DWORD),
            ("exe", ctypes.c_wchar * 260),
        ]

    entry = Entry()
    entry.size = ctypes.sizeof(Entry)
    found: set[int] = set()
    try:
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            if entry.exe.casefold() == "capcut.exe":
                found.add(entry.pid)
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return found
