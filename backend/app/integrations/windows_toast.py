"""Windows toast notification for a finished export (no extra dependencies)."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

logger = logging.getLogger(__name__)

# PowerShell's registered AppUserModelID lets an unpackaged app raise a toast.
_APP_ID = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe"

_SCRIPT = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($env:OCCB_TOAST_XML)
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:OCCB_TOAST_APP).Show($toast)
"""


def notify_export_success(path: Path) -> None:
    """Show "export succeeded" without blocking the job; failures are only logged."""
    if os.name != "nt":
        return
    xml = (
        "<toast><visual><binding template='ToastGeneric'>"
        "<text>Export thành công</text>"
        f"<text>{escape(path.name)}</text>"
        f"<text>{escape(str(path.parent))}</text>"
        "</binding></visual></toast>"
    )
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
            env={**os.environ, "OCCB_TOAST_XML": xml, "OCCB_TOAST_APP": _APP_ID},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        logger.warning("Export notification could not be shown.")
