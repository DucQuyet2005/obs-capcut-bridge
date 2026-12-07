"""Optional native Windows file/folder selection, invoked only by user action."""

import json
import subprocess
import sys


def pick_path(*, folder: bool = False) -> dict[str, str | None]:
    if getattr(sys, "frozen", False):
        try:
            result = subprocess.run(
                [sys.executable, "--native-picker", "folder" if folder else "video"],
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            return {"status": "unavailable"}
        return _read_picker_result(result)

    script = """
import json
import tkinter as tk
from tkinter import filedialog
root = tk.Tk()
root.withdraw()
path = filedialog.askdirectory(mustexist=True) if FOLDER else filedialog.askopenfilename(filetypes=[('Video files', '*.mkv *.mp4 *.mov *.flv *.ts'), ('All files', '*.*')])
root.destroy()
print(json.dumps({'path': path or None}))
"""
    try:
        result = subprocess.run(
            [sys.executable, "-c", script.replace("FOLDER", repr(folder))],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {"status": "unavailable"}
    return _read_picker_result(result)


def run_picker_helper(*, folder: bool) -> int:
    """Run the native dialog from the packaged app's main thread."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        print(json.dumps({"status": "unavailable"}))
        return 0

    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = (
            filedialog.askdirectory(mustexist=True, parent=root)
            if folder
            else filedialog.askopenfilename(
                parent=root,
                filetypes=[
                    ("Video files", "*.mkv *.mp4 *.mov *.flv *.ts"),
                    ("All files", "*.*"),
                ],
            )
        )
        root.destroy()
        print(json.dumps({"path": path or None}))
    except (OSError, RuntimeError, tk.TclError):
        print(json.dumps({"status": "unavailable"}))
    return 0


def _read_picker_result(result: subprocess.CompletedProcess[str]) -> dict[str, str | None]:
    if result.returncode:
        return {"status": "unavailable"}
    try:
        payload = json.loads(result.stdout.strip())
    except (json.JSONDecodeError, ValueError):
        return {"status": "unavailable"}
    if payload.get("status") == "unavailable":
        return {"status": "unavailable"}
    path = payload.get("path")
    return {"path": path if isinstance(path, str) and path else None}
