import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import JobRecord
from app.services.export_settings import (
    ExportFolderError,
    allocate_export_path,
    get_export_folder,
    save_export_folder,
    validate_export_folder,
)


def test_saved_folder_persists_between_sessions(tmp_path):
    with TestClient(app) as client:
        response = client.put("/api/v1/settings/export", json={"output_dir": str(tmp_path)})
        assert response.status_code == 200
        assert response.json()["output_dir"] == str(tmp_path.resolve())
    with SessionLocal() as session:
        assert get_export_folder(session) == str(tmp_path.resolve())


@pytest.mark.parametrize(
    "value", ["relative/folder", "  ", "~unknown-export-user", "C:/bad\x00folder"]
)
def test_invalid_folder_does_not_replace_saved_setting(tmp_path, value):
    with SessionLocal() as session:
        save_export_folder(session, str(tmp_path))
    with TestClient(app) as client:
        assert client.put("/api/v1/settings/export", json={"output_dir": value}).status_code == 422
        assert client.get("/api/v1/settings/export").json()["output_dir"] == str(tmp_path.resolve())


def test_missing_folder_and_file_are_rejected(tmp_path):
    file = tmp_path / "file"
    file.write_text("data")
    for path in (file, tmp_path / "missing"):
        with pytest.raises(ExportFolderError):
            validate_export_folder(str(path))
    assert not (tmp_path / "missing").exists()


def test_unwritable_folder_is_rejected(tmp_path, monkeypatch):
    def denied(**kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr("app.services.export_settings.TemporaryFile", denied)
    with pytest.raises(ExportFolderError, match="Cannot write"):
        validate_export_folder(str(tmp_path))


def test_destination_avoids_existing_files_and_reserved_jobs(tmp_path):
    with SessionLocal() as session:
        save_export_folder(session, str(tmp_path))
        (tmp_path / "Day 465.mp4").write_bytes(b"existing")
        reserved = tmp_path / "Day 465-000002.mp4"
        session.add(
            JobRecord(
                status="QUEUED",
                source_path="source",
                template_path="template",
                candidate_path=str(reserved),
            )
        )
        session.flush()
        destination = allocate_export_path(session, 2, "Day 465")
        assert destination == tmp_path / "Day 465-000002-2.mp4"
        assert (tmp_path / "Day 465.mp4").read_bytes() == b"existing"
        assert allocate_export_path(session, 3, "Lesson: 1") == tmp_path / "Lesson_ 1.mp4"
        assert allocate_export_path(session, 3, "CON") == tmp_path / "_CON.mp4"


def test_folder_picker_cancellation_and_unavailable(monkeypatch):
    with TestClient(app) as client:
        for result in ({"path": None}, {"status": "unavailable"}):
            monkeypatch.setattr(
                "app.api.routes.system._pick_video", lambda result=result, **kwargs: result
            )
            assert client.post("/api/v1/system/pick-folder").json() == result


def test_abandoned_jobs_do_not_reserve_export_name(tmp_path, monkeypatch):
    from app.models import JobRecord
    from app.services import export_settings

    monkeypatch.setattr(export_settings, "get_export_folder", lambda session: str(tmp_path))
    monkeypatch.setattr(export_settings, "validate_export_folder", lambda folder: tmp_path)

    class Rows:
        def execute(self, _query):
            return [(str(tmp_path / "Day 467.mp4"), None, "WAITING_FOR_USER")]

        def get(self, *_):
            return object()

    assert export_settings.allocate_export_path(Rows(), 9, "Day 467") == tmp_path / "Day 467.mp4"
    assert JobRecord  # model import stays valid
