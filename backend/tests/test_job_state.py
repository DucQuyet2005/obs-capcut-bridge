import pytest

from app.domain.jobs import JobStatus, transition


def test_job_must_verify_output_before_completion() -> None:
    with pytest.raises(ValueError, match="output verification"):
        transition(JobStatus.VERIFYING_OUTPUT, JobStatus.COMPLETED)
    assert (
        transition(JobStatus.VERIFYING_OUTPUT, JobStatus.COMPLETED, output_verified=True)
        is JobStatus.COMPLETED
    )


def test_job_rejects_skipped_workflow_steps() -> None:
    with pytest.raises(ValueError, match="Invalid job transition"):
        transition(JobStatus.QUEUED, JobStatus.COMPLETED, output_verified=True)
