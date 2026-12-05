from enum import StrEnum


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    VALIDATING = "VALIDATING"
    CLONING_TEMPLATE = "CLONING_TEMPLATE"
    REPLACING_MEDIA = "REPLACING_MEDIA"
    UPDATING_TIMELINE = "UPDATING_TIMELINE"
    OPENING_CAPCUT = "OPENING_CAPCUT"
    EDITING = "EDITING"
    EXPORTING = "EXPORTING"
    VERIFYING_OUTPUT = "VERIFYING_OUTPUT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    WAITING_FOR_USER = "WAITING_FOR_USER"


_TRANSITIONS = {
    JobStatus.QUEUED: {
        JobStatus.VALIDATING,
        JobStatus.OPENING_CAPCUT,
        JobStatus.WAITING_FOR_USER,
        JobStatus.CANCELLED,
    },
    JobStatus.VALIDATING: {
        JobStatus.CLONING_TEMPLATE,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
        JobStatus.WAITING_FOR_USER,
    },
    JobStatus.CLONING_TEMPLATE: {JobStatus.REPLACING_MEDIA, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.REPLACING_MEDIA: {JobStatus.UPDATING_TIMELINE, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.UPDATING_TIMELINE: {JobStatus.OPENING_CAPCUT, JobStatus.FAILED, JobStatus.CANCELLED},
    JobStatus.OPENING_CAPCUT: {
        JobStatus.EDITING,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
        JobStatus.WAITING_FOR_USER,
    },
    JobStatus.EDITING: {
        JobStatus.EXPORTING,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
        JobStatus.WAITING_FOR_USER,
    },
    JobStatus.EXPORTING: {
        JobStatus.VERIFYING_OUTPUT,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
        JobStatus.WAITING_FOR_USER,
    },
    JobStatus.VERIFYING_OUTPUT: {
        JobStatus.COMPLETED,
        JobStatus.FAILED,
        JobStatus.WAITING_FOR_USER,
    },
    JobStatus.WAITING_FOR_USER: {
        JobStatus.EDITING,
        JobStatus.VERIFYING_OUTPUT,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.COMPLETED: set(),
    JobStatus.FAILED: set(),
    JobStatus.CANCELLED: set(),
}


def transition(
    current: JobStatus, target: JobStatus, *, output_verified: bool = False
) -> JobStatus:
    if target not in _TRANSITIONS[current]:
        raise ValueError(f"Invalid job transition: {current} -> {target}")
    if target is JobStatus.COMPLETED and not output_verified:
        raise ValueError("A job can only complete after output verification.")
    return target
