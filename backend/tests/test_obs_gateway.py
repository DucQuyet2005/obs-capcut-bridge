import logging
import time
from io import StringIO
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.integrations.obs.websocket_gateway import ObsWebSocketGateway
from app.main import app


class FakeRequestClient:
    def __init__(self, *, fail_heartbeat: bool = False) -> None:
        self.fail_heartbeat = fail_heartbeat
        self.disconnected = False

    def get_version(self) -> object:
        if self.fail_heartbeat:
            self.fail_heartbeat = False
            raise OSError("private password in exception")
        return object()

    def disconnect(self) -> None:
        self.disconnected = True


class FakeCallbackRegistry:
    def __init__(self) -> None:
        self.functions = []

    def register(self, function: object) -> None:
        self.functions.append(function)


class FakeEventClient:
    def __init__(self) -> None:
        self.callback = FakeCallbackRegistry()
        self.disconnected = False

    def disconnect(self) -> None:
        self.disconnected = True

    def emit(self, event: object) -> None:
        for function in self.callback.functions:
            function(event)


def make_gateway(
    factory: object,
    on_stopped: object = lambda _: None,
    **timings: object,
) -> ObsWebSocketGateway:
    return ObsWebSocketGateway(
        Settings(obs_host="127.0.0.1", obs_port=4455, obs_password="test-secret"),
        on_stopped,
        factory,
        **timings,
    )


def wait_until(predicate: object, timeout: float = 1.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError("condition was not met before timeout")


def test_dependency_missing_state() -> None:
    def missing_dependency(*_: object) -> object:
        raise ModuleNotFoundError("obsws_python")

    gateway = make_gateway(missing_dependency)
    gateway.start()
    try:
        wait_until(lambda: gateway.status().state == "dependency_missing")
        assert gateway.status().connected is False
    finally:
        gateway.stop()


def test_unreachable_state() -> None:
    def refused(*_: object) -> object:
        raise ConnectionRefusedError("test-secret")

    gateway = make_gateway(refused)
    gateway.start()
    try:
        wait_until(
            lambda: gateway.status().state == "disabled_or_unreachable"
            and gateway.status().last_error is not None
        )
        assert gateway.status().last_error == "OBS WebSocket connection unavailable."
        assert "test-secret" not in str(gateway.status())
    finally:
        gateway.stop()


def test_auth_failed_state() -> None:
    from obsws_python.error import OBSSDKError

    def auth_failed(*_: object) -> object:
        raise OBSSDKError("authentication failed: test-secret")

    gateway = make_gateway(auth_failed)
    gateway.start()
    try:
        wait_until(lambda: gateway.status().state == "auth_failed")
        assert gateway.status().last_error == "OBS authentication failed."
        assert "test-secret" not in str(gateway.status())
    finally:
        gateway.stop()


def test_connected_and_stopped_event_calls_callback_once() -> None:
    events: list[object] = []
    event_timestamps_seen_by_callback: list[object] = []
    request = FakeRequestClient()
    event = FakeEventClient()

    def factory(*_: object) -> tuple[FakeRequestClient, FakeEventClient]:
        return request, event

    gateway_ref: list[ObsWebSocketGateway] = []

    def on_stopped(path: str) -> None:
        events.append(path)
        event_timestamps_seen_by_callback.append(gateway_ref[0].status().last_event_at)

    gateway = make_gateway(factory, on_stopped, heartbeat_seconds=0.5)
    gateway_ref.append(gateway)
    gateway.start()
    try:
        wait_until(lambda: gateway.status().connected)
        callback = event.callback.functions[0]
        assert callback.__name__ == "on_record_state_changed"
        event.emit(
            SimpleNamespace(
                output_active=False,
                output_state="OBS_WEBSOCKET_OUTPUT_STOPPED",
                output_path="C:/videos/lesson.mkv",
            )
        )
        assert events == ["C:/videos/lesson.mkv"]
        assert event_timestamps_seen_by_callback == [None]
        assert gateway.status().state == "connected"
        assert gateway.status().last_event_at is not None
    finally:
        gateway.stop()


def test_non_stop_event_is_ignored_and_active_state_tracks_event() -> None:
    events: list[str] = []
    event = FakeEventClient()

    def factory(*_: object) -> tuple[FakeRequestClient, FakeEventClient]:
        return FakeRequestClient(), event

    gateway = make_gateway(factory, events.append)
    gateway.start()
    try:
        wait_until(lambda: gateway.status().connected)
        event.emit(
            SimpleNamespace(
                output_active=True,
                output_state="OBS_WEBSOCKET_OUTPUT_STARTED",
                output_path="C:/videos/lesson.mkv",
            )
        )
        assert events == []
        assert gateway.status().recording_active is True
        assert gateway.status().last_event_at is not None
        event.emit(
            SimpleNamespace(
                output_active=False,
                output_state="OBS_WEBSOCKET_OUTPUT_STOPPED",
                output_path=" ",
            )
        )
        assert events == []
    finally:
        gateway.stop()


def test_heartbeat_failure_reconnects() -> None:
    clients: list[tuple[FakeRequestClient, FakeEventClient]] = []

    def factory(*_: object) -> tuple[FakeRequestClient, FakeEventClient]:
        request = FakeRequestClient(fail_heartbeat=not clients)
        event = FakeEventClient()
        clients.append((request, event))
        return request, event

    gateway = make_gateway(
        factory,
        heartbeat_seconds=0.01,
        reconnect_initial_seconds=0.01,
        reconnect_max_seconds=0.02,
    )
    gateway.start()
    try:
        wait_until(lambda: len(clients) >= 2)
        assert clients[0][0].disconnected
        wait_until(lambda: gateway.status().connected)
    finally:
        gateway.stop()


def test_callback_exception_does_not_kill_supervisor() -> None:
    event = FakeEventClient()

    def factory(*_: object) -> tuple[FakeRequestClient, FakeEventClient]:
        return FakeRequestClient(), event

    def callback(_: str) -> None:
        raise RuntimeError("test-secret")

    gateway = make_gateway(factory, callback, heartbeat_seconds=0.01)
    gateway.start()
    try:
        wait_until(lambda: gateway.status().connected)
        event.emit(
            SimpleNamespace(
                output_active=False,
                output_state="OBS_WEBSOCKET_OUTPUT_STOPPED",
                output_path="C:/videos/lesson.mkv",
            )
        )
        assert gateway.status().connected
    finally:
        gateway.stop()


def test_obs_library_info_password_is_not_logged() -> None:
    request = FakeRequestClient()
    event = FakeEventClient()

    def factory(*_: object) -> tuple[FakeRequestClient, FakeEventClient]:
        logging.getLogger("obsws_python.client").info("Connecting password='test-secret'")
        return request, event

    library_logger = logging.getLogger("obsws_python")
    output = StringIO()
    capture = logging.StreamHandler(output)
    library_logger.addHandler(capture)
    gateway = make_gateway(factory)
    gateway.start()
    try:
        wait_until(lambda: gateway.status().connected)
        capture.flush()
        assert "test-secret" not in output.getvalue()
        assert "test-secret" not in str(gateway.status())
    finally:
        gateway.stop()
        library_logger.removeHandler(capture)


def test_obs_status_and_reconnect_endpoint_shape() -> None:
    with TestClient(app) as client:
        status = client.get("/api/v1/obs/status")
        reconnect = client.post("/api/v1/obs/reconnect")

    assert status.status_code == reconnect.status_code == 200
    body = status.json()
    assert {
        "connected",
        "configured",
        "host",
        "port",
        "message",
        "state",
        "recording_active",
        "last_event_at",
        "last_error",
    } <= body.keys()
    assert body["state"] == "disabled"
    assert "disabled" in body["message"]
    assert reconnect.json()["message"] == "OBS integration is disabled by OCCB_OBS_ENABLED."

