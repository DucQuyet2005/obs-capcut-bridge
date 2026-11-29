from fastapi.testclient import TestClient

from app.main import FRONTEND_DIST, app


def test_built_frontend_is_served_when_present() -> None:
    if not (FRONTEND_DIST / "index.html").exists():
        return
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "OBS CapCut Bridge" in response.text
