"""Threaded OBS WebSocket connection and recording event intake."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ObsGatewayStatus:
    state: str
    connected: bool
    recording_active: bool
    last_event_at: datetime | None
    last_error: str | None


ClientFactory = Callable[[str, int, str | None], tuple[Any, Any]]


def _obsws_client_factory(host: str, port: int, password: str | None) -> tuple[Any, Any]:
    from obsws_python import EventClient, ReqClient

    kwargs = {"host": host, "port": port, "password": password or "", "timeout": 3}
    return ReqClient(**kwargs), EventClient(**kwargs)


class ObsWebSocketGateway:
    """Own OBS clients and reconnect supervision without knowing about persistence."""

    def __init__(
        self,
        config: Settings,
        on_recording_stopped: Callable[[str], None],
        client_factory: ClientFactory = _obsws_client_factory,
        *,
        heartbeat_seconds: float = 5,
        reconnect_initial_seconds: float = 1,
        reconnect_max_seconds: float | None = None,
    ) -> None:
        self.config = config
        self.on_recording_stopped = on_recording_stopped
        self.client_factory = client_factory
        self.heartbeat_seconds = heartbeat_seconds
        self.reconnect_max_seconds = reconnect_max_seconds or config.obs_reconnect_max_seconds
        self.reconnect_initial_seconds = min(
            reconnect_initial_seconds, self.reconnect_max_seconds
        )
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._retry_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._request_client: Any | None = None
        self._event_client: Any | None = None
        self._state = "disabled_or_unreachable"
        self._connected = False
        self._recording_active = False
        self._last_event_at: datetime | None = None
        self._last_error: str | None = None

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._retry_event.clear()
            self._thread = threading.Thread(target=self._supervise, name="obs-websocket", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._retry_event.set()
        thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=max(1.0, self.heartbeat_seconds + 1))
        self._disconnect_clients()
        self._set_status(
            state="disabled_or_unreachable",
            connected=False,
            error="OBS integration is stopped.",
        )

    def reconnect(self) -> None:
        self._retry_event.set()

    def status(self) -> ObsGatewayStatus:
        with self._lock:
            return ObsGatewayStatus(
                state=self._state,
                connected=self._connected,
                recording_active=self._recording_active,
                last_event_at=self._last_event_at,
                last_error=self._last_error,
            )

    def _set_status(self, *, state: str, connected: bool, error: str | None) -> None:
        with self._lock:
            self._state = state
            self._connected = connected
            self._last_error = error

    def _supervise(self) -> None:
        delay = self.reconnect_initial_seconds
        while not self._stop_event.is_set():
            connecting = True
            try:
                self._connect()
                connecting = False
                while not self._stop_event.is_set():
                    if self._retry_event.wait(self.heartbeat_seconds):
                        self._retry_event.clear()
                        break
                    request_client = self._request_client
                    if request_client is None:
                        raise OSError("OBS request client disconnected")
                    request_client.get_version()
                    delay = self.reconnect_initial_seconds
                self._disconnect_clients()
            except ModuleNotFoundError:
                self._set_status(
                    state="dependency_missing", connected=False, error="obsws-python is not installed."
                )
                logger.warning("OBS integration unavailable: obsws-python is not installed")
                self._stop_event.wait(min(delay, self.reconnect_max_seconds))
                delay = min(delay * 2, self.reconnect_max_seconds)
            except Exception as exc:  # noqa: BLE001
                # Never include exception text: dependency exceptions may contain connection details.
                auth_failed = connecting and self._is_auth_error(exc)
                state = "auth_failed" if auth_failed else "disabled_or_unreachable"
                error = "OBS authentication failed." if auth_failed else "OBS WebSocket connection unavailable."
                self._set_status(state=state, connected=False, error=error)
                logger.warning("OBS WebSocket connection failed (%s)", type(exc).__name__)
                self._disconnect_clients()
                self._retry_event.wait(delay)
                self._retry_event.clear()
                delay = min(delay * 2, self.reconnect_max_seconds)
            finally:
                if self._stop_event.is_set():
                    self._disconnect_clients()

    def _connect(self) -> None:
        # obsws-python's ObsClient logs password=... at INFO and its clients' repr includes it.
        obs_logger = logging.getLogger("obsws_python")
        obs_logger.setLevel(logging.WARNING)
        obs_logger.propagate = False
        request_client, event_client = self.client_factory(
            self.config.obs_host, self.config.obs_port, self.config.obs_password
        )

        def on_record_state_changed(event: Any) -> None:
            self._handle_record_state_changed(event)

        event_client.callback.register(on_record_state_changed)
        self._request_client = request_client
        self._event_client = event_client
        self._set_status(state="connected", connected=True, error=None)
        logger.info("Connected to OBS WebSocket at %s:%s", self.config.obs_host, self.config.obs_port)

    def _handle_record_state_changed(self, event: Any) -> None:
        output_active = bool(getattr(event, "output_active", False))
        output_state = getattr(event, "output_state", None)
        output_path = getattr(event, "output_path", None)
        with self._lock:
            self._recording_active = output_active
        if output_state == "OBS_WEBSOCKET_OUTPUT_STOPPED" and isinstance(output_path, str):
            path = output_path.strip()
            if path:
                try:
                    self.on_recording_stopped(path)
                except Exception as exc:  # noqa: BLE001
                    logger.error("OBS recording callback failed (%s)", type(exc).__name__)
        # Publish the event only after a stopped recording has been registered so
        # dock clients that react to this timestamp see the completed DB update.
        with self._lock:
            self._last_event_at = datetime.now(UTC)

    @staticmethod
    def _is_auth_error(exc: Exception) -> bool:
        # obsws-python defines no auth subclass; authentication errors are OBSSDKError
        # messages from authenticate(). Only classify that base error at construction time.
        try:
            from obsws_python.error import OBSSDKError, OBSSDKRequestError, OBSSDKTimeoutError
        except ModuleNotFoundError:
            return False
        # A timeout is a reachability problem, not a credential problem.
        return isinstance(exc, OBSSDKError) and not isinstance(
            exc, OBSSDKRequestError | OBSSDKTimeoutError
        )

    def _disconnect_clients(self) -> None:
        event_client, request_client = self._event_client, self._request_client
        self._event_client = None
        self._request_client = None
        for client in (event_client, request_client):
            if client is None:
                continue
            try:
                disconnect = getattr(client, "disconnect", None)
                if disconnect:
                    disconnect()
            except Exception as exc:  # noqa: BLE001
                logger.debug("OBS client cleanup failed (%s)", type(exc).__name__)

