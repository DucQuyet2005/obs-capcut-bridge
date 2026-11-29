from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.api.schemas import JobListResponse, JobSummary
from app.models import JobRecord

router = APIRouter()


@router.get("/recordings")
def recordings() -> dict[str, object]:
    return {
        "status": "not_implemented",
        "items": [],
        "message": "Recording discovery requires OBS integration.",
    }


@router.get("/templates")
def templates() -> dict[str, object]:
    return {
        "status": "not_implemented",
        "items": [],
        "message": "CapCut template discovery is not implemented.",
    }


@router.get("/jobs", response_model=JobListResponse)
def jobs(session: Annotated[Session, Depends(get_database_session)]) -> JobListResponse:
    records = session.scalars(select(JobRecord).order_by(JobRecord.created_at.desc())).all()
    return JobListResponse(
        status="ready", items=[JobSummary.model_validate(record) for record in records]
    )


@router.get("/exports")
def exports() -> dict[str, object]:
    return {
        "status": "not_implemented",
        "items": [],
        "message": "Verified export discovery is not implemented.",
    }
