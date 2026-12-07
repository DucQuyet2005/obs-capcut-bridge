import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import Settings
from app.database import SessionLocal
from app.models import JobRecord, TemplateRecord, TemplateVersionRecord
from app.workers.capcut_worker import CapCutJobQueue


class FakeCapCutAutomation:
    def open_and_export(self, request, *, set_project_opened, set_exporting, is_cancelled):
        assert not is_cancelled()
        set_project_opened()
        set_exporting()
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(b"exported mp4")
        return request.output_path


def test_worker_serially_exports_then_verifies_candidate(tmp_path: Path, monkeypatch) -> None:
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "draft_content.json").write_text("{}", encoding="utf-8")
    (draft / "draft_meta_info.json").write_text(
        json.dumps({"draft_name": "Lesson 42", "tm_duration": 16_400_000}), encoding="utf-8"
    )
    source = tmp_path / "source.mkv"
    source.write_bytes(b"recording")
    package = tmp_path / "template" / "v1"
    package.mkdir(parents=True)
    template_path = str(package.resolve())
    now = datetime.now(UTC)
    with SessionLocal() as session:
        template = TemplateRecord(
            id="worker-template", name="Worker template", kind="captured_template", status="ready"
        )
        session.add(template)
        session.flush()
        version = TemplateVersionRecord(
            template_id=template.id,
            version=1,
            content_hash="a" * 64,
            snapshot_path=template_path,
            analysis_json="{}",
            mapping_json=json.dumps(
                {"export": {"resolution": "1920x1080", "fps": 30, "output_dir": None}}
            ),
        )
        session.add(version)
        record = JobRecord(
            status="QUEUED",
            source_path=str(source),
            template_path=template_path,
            draft_path=str(draft),
            request_json=json.dumps(
                {
                    "recording_id": 1,
                    "template_id": template.id,
                    "template_version": 1,
                    "text_values": {"title": "Lesson 42"},
                }
            ),
            idempotency_key="worker-test-key",
            progress=30,
            candidate_path=str(tmp_path / "pinned-folder" / "Pinned title.mp4"),
            created_at=now,
            updated_at=now,
        )
        session.add(record)
        session.commit()
        job_id = record.id

    monkeypatch.setattr(
        "app.services.jobs.verify_export",
        lambda *_args, **_kwargs: {
            "width": 1920,
            "height": 1080,
            "fps": 30,
            "duration_ms": 16_400,
            "has_audio": True,
        },
    )
    config = Settings(capcut_output_dir=str(tmp_path / "exports"))
    queue = CapCutJobQueue(config, FakeCapCutAutomation())

    async def run_worker() -> None:
        await queue.start()
        for _ in range(200):
            with SessionLocal() as session:
                status = session.get(JobRecord, job_id).status
            if status == "COMPLETED":
                break
            await asyncio.sleep(0.01)
        await queue.stop()

    asyncio.run(run_worker())

    with SessionLocal() as session:
        result = session.get(JobRecord, job_id)
        assert result.status == "COMPLETED"
        assert result.output_path == result.candidate_path
        assert Path(result.output_path) == tmp_path / "pinned-folder" / "Pinned title.mp4"
        assert Path(result.output_path).is_file()
