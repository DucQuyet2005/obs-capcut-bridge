from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_running_service() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unavailable_obs_is_not_reported_connected() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/obs/status")
    assert response.status_code == 200
    assert response.json()["connected"] is False
