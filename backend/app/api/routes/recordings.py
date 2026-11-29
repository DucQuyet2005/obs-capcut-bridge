from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.api.schemas import (
    RecordingListResponse,
    RecordingPathRequest,
    RecordingScanRequest,
    RecordingScanResponse,
    RecordingSummary,
)
from app.services.recordings import RecordingInputError, RecordingService

router = APIRouter()


@router.get("/recordings", response_model=RecordingListResponse)
def list_recordings(
    session: Annotated[Session, Depends(get_database_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> RecordingListResponse:
    records = RecordingService(session).list(limit)
    return RecordingListResponse(
        status="ready", items=[RecordingSummary.model_validate(record) for record in records]
    )


@router.post("/recordings", response_model=RecordingSummary, status_code=201)
def register_recording(
    payload: RecordingPathRequest,
    session: Annotated[Session, Depends(get_database_session)],
) -> RecordingSummary | JSONResponse:
    try:
        record = RecordingService(session).register(payload.path, source="manual")
    except RecordingInputError as error:
        return JSONResponse(status_code=422, content={"code": error.code, "detail": str(error)})
    return RecordingSummary.model_validate(record)


@router.post("/recordings/scan", response_model=RecordingScanResponse)
def scan_recordings(
    session: Annotated[Session, Depends(get_database_session)],
    payload: RecordingScanRequest | None = None,
) -> RecordingScanResponse:
    counts = RecordingService(session).scan(payload.directories if payload else None)
    return RecordingScanResponse(status="ready", **counts)
