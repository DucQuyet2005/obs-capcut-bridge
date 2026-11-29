from obsws_python.error import OBSSDKError, OBSSDKRequestError, OBSSDKTimeoutError

from app.integrations.obs.websocket_gateway import ObsWebSocketGateway


def test_only_non_timeout_sdk_errors_are_classified_as_auth_failures() -> None:
    is_auth = ObsWebSocketGateway._is_auth_error
    assert is_auth(OBSSDKError("authentication enabled but no password provided"))
    assert not is_auth(OBSSDKTimeoutError("timeout"))
    assert not is_auth(OBSSDKRequestError("GetVersion", 600, None))
    assert not is_auth(ConnectionRefusedError())
