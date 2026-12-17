"""Single-process serialized queue for CapCut UI work and restart recovery."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from contextlib import suppress
from pathlib import Path
from typing import Protocol

from sqlalchemy import select

from app.core.config import Settings, settings
from app.database import SessionLocal
from app.domain.jobs import JobStatus
from app.integrations.capcut.discovery import _json_object
from app.integrations.capcut.ui_automation import (
    CapCutAutomationError,
    CapCutUiaAutomation,
    ExportRequest,
    build_output_path,
)
from app.integrations.windows_toast import notify_export_success
from app.models import JobRecord, TemplateVersionRecord
from app.services.jobs import JobInputError, JobService

logger = logging.getLogger(__name__)

_ACTIVE_STATUSES = {
    JobStatus.OPENING_CAPCUT.value,
    JobStatus.EDITING.value,
    JobStatus.EXPORTING.value,
    JobStatus.VERIFYING_OUTPUT.value,
}
_CAPCUT_UI_LOCK = threading.Lock()


class CapCutAutomation(Protocol):
    def open_and_export(
        self,
        request: ExportRequest,
        *,
        set_project_opened,
        set_exporting,
        is_cancelled,
    ) -> Path: ...


class CapCutJobQueue:
    """One queue and one UI automation execution at a time per application process."""

    def __init__(
        self,
        config: Settings = settings,
        automation: CapCutAutomation | None = None,
    ) -> None:
        self.config = config
        self.automation = automation or CapCutUiaAutomation(config)
        self._queue: asyncio.Queue[int] = asyncio.Queue()
        self._queued: set[int] = set()
        self._queue_lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._shutdown = threading.Event()

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stopping = False
        self._shutdown.clear()
        self._recover_interrupted_jobs()
        self._task = asyncio.create_task(self._run(), name="capcut-ui-worker")
        with SessionLocal() as session:
            queued_ids = session.scalars(
                select(JobRecord.id)
                .where(JobRecord.status == JobStatus.QUEUED.value)
                .order_by(JobRecord.created_at)
            ).all()
        for job_id in queued_ids:
            await self.enqueue(job_id)

    async def stop(self) -> None:
        self._stopping = True
        self._shutdown.set()  # lets a running UI automation thread stop at its next check
        task = self._task
        if task is None:
            return
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        self._task = None

    async def enqueue(self, job_id: int) -> None:
        async with self._queue_lock:
            if self._stopping or job_id in self._queued:
                return
            self._queued.add(job_id)
            self._queue.put_nowait(job_id)

    async def _run(self) -> None:
        while not self._stopping:
            job_id = await self._queue.get()
            try:
                await self._process(job_id)
            except asyncio.CancelledError:
                raise
            except Exception:  # one failed job must not stop future work.
                logger.exception("CapCut worker failed for job %s", job_id)
                self._mark_manual_fallback(
                    job_id, "capcut_worker_error", "The CapCut worker stopped unexpectedly."
                )
            finally:
                self._queue.task_done()
                async with self._queue_lock:
                    self._queued.discard(job_id)

    async def _process(self, job_id: int) -> None:
        request = self._request(job_id)
        if request is None:
            return
        if self._is_cancelled(job_id):
            self._mark_cancelled(job_id, request.output_path)
            return
        self._set_state(
            job_id,
            JobStatus.OPENING_CAPCUT,
            40,
            "Opening the generated CapCut draft.",
            candidate_path=str(request.output_path),
        )

        def project_opened() -> None:
            if self._is_cancelled(job_id):
                raise CapCutAutomationError(
                    "job_cancelled", "Cancellation accepted at a safe point."
                )
            self._set_state(job_id, JobStatus.EDITING, 60, "Generated project is open in CapCut.")

        def exporting() -> None:
            if self._is_cancelled(job_id):
                raise CapCutAutomationError("job_cancelled", "Cancellation accepted before export.")
            self._set_state(job_id, JobStatus.EXPORTING, 70, "CapCut is exporting the MP4.")

        try:
            candidate = await asyncio.to_thread(
                self._run_locked, request, project_opened, exporting, job_id
            )
            if self._is_cancelled(job_id):
                self._mark_cancelled(job_id, candidate)
                return
            with SessionLocal() as session:
                JobService(session).verify_output(job_id, str(candidate), automatic=True)
            notify_export_success(Path(candidate))
        except CapCutAutomationError as exc:
            if exc.code == "job_cancelled" or self._is_cancelled(job_id):
                self._mark_cancelled(job_id, request.output_path)
            else:
                self._mark_manual_fallback(job_id, exc.code, str(exc), request.output_path)
        except JobInputError as exc:
            if exc.code == "job_cancel_requested" or self._is_cancelled(job_id):
                self._mark_cancelled(job_id, request.output_path)
            else:
                self._mark_manual_fallback(job_id, exc.code, str(exc), request.output_path)
        except Exception as exc:  # surface recoverable state to the user.
            logger.exception("CapCut export failed for job %s", job_id)
            self._mark_manual_fallback(
                job_id,
                "capcut_export_failed",
                f"CapCut export could not be completed ({type(exc).__name__}); export manually.",
                request.output_path,
            )

    def _run_locked(self, request, project_opened, exporting, job_id):
        with _CAPCUT_UI_LOCK:
            return self.automation.open_and_export(
                request,
                set_project_opened=project_opened,
                set_exporting=exporting,
                is_cancelled=lambda: self._shutdown.is_set() or self._is_cancelled(job_id),
            )

    def _request(self, job_id: int) -> ExportRequest | None:
        try:
            with SessionLocal() as session:
                record = session.get(JobRecord, job_id)
                if record is None or record.status != JobStatus.QUEUED.value:
                    return None
                inputs = json.loads(record.request_json or "{}")
                version = session.scalar(
                    select(TemplateVersionRecord).where(
                        TemplateVersionRecord.template_id == inputs["template_id"],
                        TemplateVersionRecord.version == inputs["template_version"],
                    )
                )
                mapping = json.loads(version.mapping_json) if version else {}
                if not isinstance(mapping, dict):
                    raise TypeError("template mapping is invalid")
                export = mapping.get("export", {})
                if not isinstance(export, dict):
                    raise TypeError("template export settings are invalid")
                draft = Path(record.draft_path or "")
                meta = _json_object(draft / "draft_meta_info.json")
                project_name = str(meta.get("draft_name") or draft.name)
                resolution = str(export.get("resolution", "1920x1080"))
                fps = float(export.get("fps", 30))
                output_path = (
                    Path(record.candidate_path)
                    if record.candidate_path
                    else build_output_path(job_id, project_name, export, self.config)
                )
                resolved_output = output_path.resolve()
                if resolved_output == Path(record.source_path).resolve():
                    raise ValueError("export destination would overwrite the source recording")
                if resolved_output.is_relative_to(Path(record.template_path).resolve()):
                    raise ValueError("export destination must not be inside the saved template")
                if resolved_output.is_relative_to(draft.resolve()):
                    raise ValueError("export destination must not be inside the generated draft")
                timeout = max(30, int(self.config.capcut_export_timeout_seconds))
                if not draft.is_dir() or not (draft / "draft_content.json").is_file():
                    raise ValueError("generated CapCut project is missing or incomplete")
                return ExportRequest(
                    job_id=job_id,
                    draft_path=draft,
                    project_name=project_name,
                    output_path=output_path,
                    resolution=resolution,
                    fps=fps,
                    timeout_seconds=timeout,
                )
        except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as exc:
            self._mark_manual_fallback(
                job_id,
                "capcut_job_inputs_invalid",
                f"The generated project settings are incomplete ({type(exc).__name__}).",
            )
            return None

    @staticmethod
    def _is_cancelled(job_id: int) -> bool:
        with SessionLocal() as session:
            record = session.get(JobRecord, job_id)
            return record is None or record.cancel_requested

    @staticmethod
    def _set_state(
        job_id: int,
        target: JobStatus,
        progress: int,
        message: str,
        *,
        candidate_path: str | None = None,
    ) -> None:
        with SessionLocal() as session:
            JobService(session).update_worker_state(
                job_id,
                target,
                progress=progress,
                message=message,
                candidate_path=candidate_path,
            )

    @staticmethod
    def _mark_manual_fallback(
        job_id: int,
        code: str,
        message: str,
        candidate_path: str | Path | None = None,
    ) -> None:
        with SessionLocal() as session:
            record = session.get(JobRecord, job_id)
            if record is None or record.status in {
                JobStatus.COMPLETED.value,
                JobStatus.CANCELLED.value,
                JobStatus.FAILED.value,
                JobStatus.WAITING_FOR_USER.value,
            }:
                return
            try:
                if record.cancel_requested:
                    # A cancel is pending and WAITING_FOR_USER is refused meanwhile;
                    # honour the cancel instead of leaving the job stuck active.
                    JobService(session).update_worker_state(
                        job_id,
                        JobStatus.CANCELLED,
                        progress=record.progress,
                        message="Job cancelled. The CapCut draft was preserved.",
                        candidate_path=str(candidate_path) if candidate_path else None,
                    )
                    return
                JobService(session).update_worker_state(
                    job_id,
                    JobStatus.WAITING_FOR_USER,
                    progress=90,
                    message=f"{message} Open the generated draft and export manually.",
                    error=code,
                    candidate_path=str(candidate_path) if candidate_path else None,
                )
            except (ValueError, JobInputError):
                logger.exception("Could not move job %s to manual fallback", job_id)

    @staticmethod
    def _mark_cancelled(job_id: int, candidate_path: str | Path | None = None) -> None:
        with SessionLocal() as session:
            record = session.get(JobRecord, job_id)
            if record is None or record.status in {
                JobStatus.COMPLETED.value,
                JobStatus.CANCELLED.value,
                JobStatus.FAILED.value,
            }:
                return
            try:
                JobService(session).update_worker_state(
                    job_id,
                    JobStatus.CANCELLED,
                    progress=record.progress,
                    message=(
                        "Job cancelled at a safe checkpoint. The CapCut draft and candidate "
                        "were preserved."
                    ),
                    candidate_path=str(candidate_path) if candidate_path else None,
                )
            except (ValueError, JobInputError):
                logger.exception("Could not cancel job %s", job_id)

    def _recover_interrupted_jobs(self) -> None:
        with SessionLocal() as session:
            interrupted = session.scalars(
                select(JobRecord).where(JobRecord.status.in_(_ACTIVE_STATUSES))
            ).all()
            for record in interrupted:
                record.status = JobStatus.WAITING_FOR_USER.value
                record.progress = min(record.progress, 90)
                record.error = "capcut_worker_interrupted"
                record.cancel_requested = False
                record.message = (
                    "The app restarted while CapCut work was active. The draft and any export "
                    "candidate were preserved; continue manually or retry."
                )
            session.commit()


_ASYNC_TEST_LOCK = asyncio.Lock()


class SerializedCapCutWorker:
    """Compatibility wrapper for async CapCut worker adapters."""

    def __init__(self, worker) -> None:
        self._worker = worker

    async def execute(self, job) -> None:
        async with _ASYNC_TEST_LOCK:
            await self._worker.execute(job)
