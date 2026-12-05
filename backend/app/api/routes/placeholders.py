from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.api.schemas import (
    JobDetail,
    JobListResponse,
    JobSummary,
    StartEditingRequest,
    VerifyJobOutputRequest,
)
from app.models import JobRecord
from app.services.jobs import JobInputError, JobService

router = APIRouter()


@router.get("/jobs", response_model=JobListResponse)
def jobs(session: Annotated[Session, Depends(get_database_session)]) -> JobListResponse:
    records = session.scalars(select(JobRecord).order_by(JobRecord.created_at.desc())).all()
    return JobListResponse(
        status="ready", items=[JobSummary.model_validate(record) for record in records]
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


@router.get("/exports")
def exports() -> dict[str, object]:
    return {
        "status": "not_implemented",
        "items": [],
        "message": "Verified export discovery is not implemented.",
    }
