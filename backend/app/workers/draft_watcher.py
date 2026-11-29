"""Background polling of the CapCut drafts root; only ever creates *suggestions*."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database import SessionLocal
from app.services.template_suggestions import TemplateSuggestionService

logger = logging.getLogger(__name__)


class DraftWatcher:
    def __init__(
        self,
        config: Settings,
        session_factory: Callable[[], Session] = SessionLocal,
    ) -> None:
        self.config = config
        self.session_factory = session_factory
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._last_scan_at: datetime | None = None
        self._last_result: dict[str, Any] | None = None
        self._last_error: str | None = None

    @property
    def enabled(self) -> bool:
        return self.config.draft_watch_seconds > 0

    def start(self) -> None:
        if not self.enabled or (self._thread and self._thread.is_alive()):
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="draft-watcher", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=5)

    def scan_once(self) -> dict[str, Any]:
        """One scan in its own session; errors are recorded, never raised."""
        try:
            with self.session_factory() as session:
                result = TemplateSuggestionService(session, self.config).scan()
            error = None
        except Exception as exc:  # noqa: BLE001 - the watcher must survive any single failure
            logger.warning("Draft scan failed (%s)", type(exc).__name__)
            result, error = {"status": "error"}, type(exc).__name__
        with self._lock:
            self._last_scan_at = datetime.now(UTC)
            self._last_result = result
            self._last_error = error
        return result

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "running": bool(self._thread and self._thread.is_alive()),
                "interval_seconds": self.config.draft_watch_seconds,
                "last_scan_at": self._last_scan_at,
                "last_result": self._last_result,
                "last_error": self._last_error,
            }

    def _run(self) -> None:
        while not self._stop.is_set():
            self.scan_once()
            if self._stop.wait(self.config.draft_watch_seconds):
                break
