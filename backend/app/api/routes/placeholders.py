from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.api.schemas import (
    ExportListResponse,
    JobDetail,
    JobListResponse,
    OpenJobArtifactRequest,
    OpenJobArtifactResponse,
    StartEditingRequest,
    VerifyJobOutputRequest,
)
from app.domain.jobs import JobStatus
from app.models import JobRecord
from app.services.job_library import ArtifactOpenError, JobLibraryService
from app.services.jobs import JobInputError, JobService

router = APIRouter()


@router.get("/jobs", response_model=JobListResponse)
def jobs(
    session: Annotated[Session, Depends(get_database_session)],
    status: JobStatus | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> JobListResponse:
    return JobListResponse.model_validate(
        JobLibraryService(session).list_jobs(status=status, limit=limit, offset=offset)
    )


@router.post("/jobs", status_code=201, response_model=JobDetail)
async def start_job(
    payload: StartEditingRequest,
    session: Annotated[Session, Depends(get_database_session)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)],
    request: Request,
) -> JobDetail | JSONResponse:
    try:
        result = JobService(session).start(
            payload.recording_id,
            payload.template_id,
            payload.template_version,
            payload.text_values,
            idempotency_key,
        )
        if result["status"] == "QUEUED":
            await request.app.state.capcut_worker.enqueue(result["id"])
        return JobDetail(**result)
    except JobInputError as error:
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "detail": str(error)},
        )


@router.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(
    job_id: int, session: Annotated[Session, Depends(get_database_session)]
) -> JobDetail | JSONResponse:
    record = session.get(JobRecord, job_id)
    if record is None:
        return JSONResponse(
            status_code=404, content={"code": "job_not_found", "detail": "Job was not found."}
        )
    return JobDetail(**JobService._detail(record))


@router.post("/jobs/{job_id}/verify-output", response_model=JobDetail)
def verify_job_output(
    job_id: int,
    payload: VerifyJobOutputRequest,
    session: Annotated[Session, Depends(get_database_session)],
) -> JobDetail | JSONResponse:
    try:
        return JobDetail(**JobService(session).verify_output(job_id, payload.output_path))
    except JobInputError as error:
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "detail": str(error)},
        )


@router.post("/jobs/{job_id}/cancel", response_model=JobDetail)
def cancel_job(
    job_id: int, session: Annotated[Session, Depends(get_database_session)]
) -> JobDetail | JSONResponse:
    try:
        return JobDetail(**JobService(session).cancel(job_id))
    except JobInputError as error:
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "detail": str(error)},
        )


@router.post("/jobs/{job_id}/retry", response_model=JobDetail)
async def retry_job(
    job_id: int,
    session: Annotated[Session, Depends(get_database_session)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)],
    request: Request,
) -> JobDetail | JSONResponse:
    try:
        result = JobService(session).retry(job_id, idempotency_key)
        if result["status"] == "QUEUED":
            await request.app.state.capcut_worker.enqueue(result["id"])
        return JobDetail(**result)
    except JobInputError as error:
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "detail": str(error)},
        )


@router.post("/jobs/{job_id}/open", response_model=OpenJobArtifactResponse)
def open_job_artifact(
    job_id: int,
    payload: OpenJobArtifactRequest,
    session: Annotated[Session, Depends(get_database_session)],
) -> OpenJobArtifactResponse | JSONResponse:
    try:
        result = JobLibraryService(session).open_artifact(job_id, payload.target)
        return OpenJobArtifactResponse(**result)
    except ArtifactOpenError as error:
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "detail": str(error)},
        )


@router.get("/exports", response_model=ExportListResponse)
def exports(
    session: Annotated[Session, Depends(get_database_session)],
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ExportListResponse:
    return ExportListResponse.model_validate(
        JobLibraryService(session).list_exports(limit=limit, offset=offset)
    )
