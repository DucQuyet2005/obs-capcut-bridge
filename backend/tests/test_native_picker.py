import json
import subprocess
import sys
import types

from app.integrations import native_picker


def test_frozen_picker_starts_helper_without_console(monkeypatch):
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, '{"path":"C:/Exports"}', "")

    monkeypatch.setattr(native_picker.sys, "frozen", True, raising=False)
    monkeypatch.setattr(native_picker.sys, "executable", "bridge.exe")
    monkeypatch.setattr(native_picker.subprocess, "run", run)

    assert native_picker.pick_path(folder=True) == {"path": "C:/Exports"}
    args, kwargs = calls[0]
    assert args == ["bridge.exe", "--native-picker", "folder"]
    assert kwargs["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_picker_helper_returns_selected_folder(monkeypatch, capsys):
    class Root:
        def withdraw(self):
            pass

        def attributes(self, *_args):
            pass

        def destroy(self):
            pass

    tk = types.ModuleType("tkinter")
    tk.TclError = type("TclError", (Exception,), {})
    tk.Tk = Root
    filedialog = types.ModuleType("tkinter.filedialog")
    filedialog.askdirectory = lambda **_kwargs: "C:/Exports"
    tk.filedialog = filedialog
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setitem(sys.modules, "tkinter.filedialog", filedialog)

    assert native_picker.run_picker_helper(folder=True) == 0
    assert json.loads(capsys.readouterr().out) == {"path": "C:/Exports"}


def test_picker_helper_reports_cancellation(monkeypatch, capsys):
    class Root:
        def withdraw(self):
            pass

        def attributes(self, *_args):
            pass

        def destroy(self):
            pass

    tk = types.ModuleType("tkinter")
    tk.TclError = type("TclError", (Exception,), {})
    tk.Tk = Root
    filedialog = types.ModuleType("tkinter.filedialog")
    filedialog.askdirectory = lambda **_kwargs: ""
    tk.filedialog = filedialog
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setitem(sys.modules, "tkinter.filedialog", filedialog)

    assert native_picker.run_picker_helper(folder=True) == 0
    assert json.loads(capsys.readouterr().out) == {"path": None}
