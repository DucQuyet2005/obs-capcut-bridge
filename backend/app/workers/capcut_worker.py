import asyncio
from typing import Protocol

from app.domain.jobs import JobStatus

_CAPCUT_UI_LOCK = asyncio.Lock()


class CapCutJob(Protocol):
    id: int
    status: JobStatus


class CapCutWorker(Protocol):
    async def execute(self, job: CapCutJob) -> None: ...


class SerializedCapCutWorker:
    """Serializes CapCut desktop access across worker instances in this process."""

    def __init__(self, worker: CapCutWorker) -> None:
        self._worker = worker

    async def execute(self, job: CapCutJob) -> None:
        async with _CAPCUT_UI_LOCK:
            await self._worker.execute(job)
