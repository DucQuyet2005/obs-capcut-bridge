from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.api.schemas import normalize_datetime_values
from app.services.template_suggestions import TemplateSuggestionService
from app.services.templates import TemplateInputError

router = APIRouter()


class AcceptSuggestionRequest(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    set_default: bool = False


def _error(error: TemplateInputError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code, content={"code": error.code, "detail": str(error)}
    )


@router.get("/template-suggestions")
def list_suggestions(
    session: Annotated[Session, Depends(get_database_session)], status: str | None = "pending"
) -> dict[str, object]:
    service = TemplateSuggestionService(session)
    items = [normalize_datetime_values(service.summary(item)) for item in service.list(status)]
    return {"status": "ready", "items": items}


@router.post("/template-suggestions/scan")
def scan_now(
    request: Request, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object]:
    watcher = getattr(request.app.state, "draft_watcher", None)
    result = TemplateSuggestionService(session).scan()
    return {**result, "watcher": normalize_datetime_values(watcher.status()) if watcher else None}


@router.post("/template-suggestions/{suggestion_id}/accept", response_model=None)
def accept_suggestion(
    suggestion_id: int,
    payload: AcceptSuggestionRequest,
    session: Annotated[Session, Depends(get_database_session)],
) -> dict[str, object] | JSONResponse:
    service = TemplateSuggestionService(session)
    try:
        suggestion = service.accept(suggestion_id, payload.name, payload.set_default)
    except TemplateInputError as error:
        return _error(error)
    return normalize_datetime_values(service.summary(suggestion))


@router.post("/template-suggestions/{suggestion_id}/dismiss", response_model=None)
def dismiss_suggestion(
    suggestion_id: int, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object] | JSONResponse:
    service = TemplateSuggestionService(session)
    try:
        suggestion = service.dismiss(suggestion_id)
    except TemplateInputError as error:
        return _error(error)
    return normalize_datetime_values(service.summary(suggestion))


@router.get("/template-suggestions/{suggestion_id}/cover", response_model=None)
def suggestion_cover(
    suggestion_id: int, session: Annotated[Session, Depends(get_database_session)]
) -> FileResponse | JSONResponse:
    try:
        return FileResponse(TemplateSuggestionService(session).cover_path(suggestion_id))
    except TemplateInputError as error:
        return _error(error)
