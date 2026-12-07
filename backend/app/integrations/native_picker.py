"""Optional native Windows file/folder selection, invoked only by user action."""

import json
import subprocess
import sys


def pick_path(*, folder: bool = False) -> dict[str, str | None]:
    if getattr(sys, "frozen", False):
        try:
            import tkinter as tk
            from tkinter import filedialog
        except ImportError:
            return {"status": "unavailable"}
        try:
            root = tk.Tk()
            root.withdraw()
            path = (
                filedialog.askdirectory(mustexist=True)
                if folder
                else filedialog.askopenfilename(
                    filetypes=[
                        ("Video files", "*.mkv *.mp4 *.mov *.flv *.ts"),
                        ("All files", "*.*"),
                    ]
                )
            )
            root.destroy()
            return {"path": path or None}
        except (OSError, RuntimeError, tk.TclError):
            return {"status": "unavailable"}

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
    if result.returncode:
        return {"status": "unavailable"}
    try:
        payload = json.loads(result.stdout.strip())
    except (json.JSONDecodeError, ValueError):
        return {"status": "unavailable"}
    return {"path": payload.get("path")}
