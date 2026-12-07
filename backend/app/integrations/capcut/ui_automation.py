"""Fail-closed CapCut UI automation using named Windows UI Automation controls."""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings, settings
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
            from pywinauto import Application, Desktop
        except ImportError as exc:
            raise CapCutAutomationError(
                "capcut_ui_dependency_missing",
                "Install the optional Windows CapCut automation dependencies to enable export.",
            ) from exc

        app = self._connect_or_start(Application, exe_path)
        window = self._main_window(app)
        self._open_exact_project(window, request)
        if is_cancelled():
            raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
        set_project_opened()

        export_button = self._named_control(window, "Button", {"export"})
        if export_button is None:
            raise CapCutAutomationError(
                "capcut_export_control_unavailable",
                "CapCut does not expose a named Export button in its current UI.",
            )
        try:
            export_button.click()
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_control_failed",
                "CapCut's named Export control could not be invoked.",
            ) from exc

        dialog = self._wait_for_export_dialog(Desktop, request.timeout_seconds)
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        if request.output_path.exists():
            raise CapCutAutomationError(
                "export_destination_exists", "The job's export destination already contains a file."
            )
        self._configure_export(dialog, request)
        if is_cancelled():
            raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
        start_button = self._named_control(dialog, "Button", {"export"})
        if start_button is None:
            raise CapCutAutomationError(
                "capcut_export_control_unavailable",
                "The export dialog does not expose a named Export button.",
            )
        try:
            start_button.click()
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_export_start_failed", "CapCut could not start the export."
            ) from exc
        set_exporting()
        self._wait_for_stable_file(request.output_path, request.timeout_seconds)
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

    @staticmethod
    def _main_window(app):
        try:
            window = app.top_window()
            if not window.exists(timeout=2) or not window.is_visible():
                raise RuntimeError("window unavailable")
            return window
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_window_unavailable", "The CapCut window could not be identified."
            ) from exc

    def _open_exact_project(self, window, request: ExportRequest) -> None:
        title = self._window_title(window).casefold()
        expected = request.project_name.casefold()
        if expected and expected in title:
            return
        if title and "capcut" not in title and "home" not in title:
            raise CapCutAutomationError(
                "capcut_session_ambiguous",
                "CapCut already has a different project open; it was left untouched.",
            )
        matches = []
        for item in self._descendants(window):
            name = self._control_name(item).casefold()
            if name != expected:
                continue
            target = item
            for _ in range(5):
                if self._control_type(target) in {"Button", "ListItem", "Pane", "Custom"}:
                    matches.append(target)
                    break
                try:
                    target = target.parent()
                except Exception:  # noqa: BLE001 - stale UIA element may not have a parent.
                    break
        if len(matches) != 1:
            raise CapCutAutomationError(
                "capcut_project_card_unavailable",
                "CapCut did not expose one unique UIA project card for the generated draft.",
            )
        try:
            matches[0].click_input()
        except Exception as exc:
            raise CapCutAutomationError(
                "capcut_project_open_failed",
                "The generated CapCut project card could not be opened.",
            ) from exc
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if request.project_name.casefold() in self._window_title(window).casefold():
                return
            time.sleep(0.5)
        raise CapCutAutomationError(
            "capcut_project_identity_unconfirmed",
            "CapCut did not confirm the generated project identity after opening it.",
        )

    def _wait_for_export_dialog(self, desktop_type, timeout_seconds: int):
        deadline = time.monotonic() + min(timeout_seconds, 60)
        while time.monotonic() < deadline:
            for window in desktop_type(backend="uia").windows(visible_only=True):
                title = self._window_title(window).casefold()
                if "export" in title and self._named_control(window, "Button", {"export"}):
                    return window
                if self._named_control(window, "Edit", {"name", "file name", "filename"}):
                    return window
            time.sleep(0.5)
        raise CapCutAutomationError(
            "capcut_export_dialog_unavailable",
            "CapCut did not expose a named export dialog within the timeout.",
        )

    def _configure_export(self, dialog, request: ExportRequest) -> None:
        controls = list(self._descendants(dialog))
        self._set_control(
            self._find(controls, "Edit", {"name", "file name", "filename", "export name"}),
            request.output_path.stem,
            "capcut_export_name_unavailable",
            "The export name field is not accessible by name.",
        )
        self._set_control(
            self._find(controls, "Edit", {"save to", "location", "export location", "folder"}),
            str(request.output_path.parent),
            "capcut_export_folder_unavailable",
            "The export folder field is not accessible by name.",
        )
        self._select_control(
            self._find(controls, "ComboBox", {"resolution", "size"}),
            request.resolution,
            "capcut_export_resolution_unavailable",
            "The export resolution selector is not accessible by name.",
        )
        self._select_control(
            self._find(controls, "ComboBox", {"frame rate", "fps"}),
            f"{request.fps:g} fps",
            "capcut_export_fps_unavailable",
            "The export frame-rate selector is not accessible by name.",
        )

    @classmethod
    def _named_control(cls, root, control_type: str, names: set[str]):
        return cls._find(list(cls._descendants(root)), control_type, names)

    @classmethod
    def _find(cls, controls, control_type: str, names: set[str]):
        matches = [
            item
            for item in controls
            if cls._control_type(item) == control_type
            and cls._control_name(item).strip().casefold() in names
        ]
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _set_control(control, value: str, code: str, detail: str) -> None:
        if control is None:
            raise CapCutAutomationError(code, detail)
        try:
            control.set_edit_text(value)
            if control.get_value().strip() != value:
                raise RuntimeError("value not accepted")
        except Exception as exc:
            raise CapCutAutomationError(code, detail) from exc

    @staticmethod
    def _select_control(control, value: str, code: str, detail: str) -> None:
        if control is None:
            raise CapCutAutomationError(code, detail)
        try:
            control.select(value)
        except Exception as exc:
            raise CapCutAutomationError(code, detail) from exc

    @classmethod
    def _wait_for_stable_file(cls, path: Path, timeout_seconds: int) -> None:
        deadline = time.monotonic() + timeout_seconds
        previous_size = -1
        stable_count = 0
        while time.monotonic() < deadline:
            if path.is_file():
                try:
                    size = path.stat().st_size
                except OSError:
                    size = 0
                if size > 0 and size == previous_size:
                    stable_count += 1
                    if stable_count >= 3:
                        return
                else:
                    stable_count = 0
                previous_size = size
            time.sleep(1)
        raise CapCutAutomationError(
            "capcut_export_timeout",
            "CapCut did not produce a stable MP4 before the export timeout.",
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
    def _window_title(window) -> str:
        try:
            return str(window.window_text() or "")
        except Exception:  # noqa: BLE001 - UIA provider errors are build dependent.
            return ""
