from fastapi.testclient import TestClient

from app.main import app


def test_jobs_endpoint_reads_persistent_store() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/jobs")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert isinstance(response.json()["items"], list)
