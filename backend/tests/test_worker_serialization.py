import asyncio

from app.domain.jobs import JobStatus
from app.workers.capcut_worker import SerializedCapCutWorker


class FakeJob:
    def __init__(self, identifier: int) -> None:
        self.id = identifier
        self.status = JobStatus.QUEUED


class RecordingWorker:
    def __init__(self, tracker: dict[str, int]) -> None:
        self.tracker = tracker

    async def execute(self, job: FakeJob) -> None:
        self.tracker["active"] += 1
        self.tracker["maximum"] = max(self.tracker["maximum"], self.tracker["active"])
        await asyncio.sleep(0.01)
        self.tracker["active"] -= 1


def test_capcut_access_is_serialized_across_worker_instances() -> None:
    tracker = {"active": 0, "maximum": 0}
    first = SerializedCapCutWorker(RecordingWorker(tracker))
    second = SerializedCapCutWorker(RecordingWorker(tracker))

    async def run() -> None:
        await asyncio.gather(first.execute(FakeJob(1)), second.execute(FakeJob(2)))

    asyncio.run(run())
    assert tracker["maximum"] == 1
