from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.api.schemas import (
    TemplateCaptureRequest,
    TemplateDiscoveryResponse,
    TemplateImportRequest,
    TemplateListResponse,
    TemplateMappingRequest,
    normalize_datetime_values,
)
from app.services.templates import TemplateInputError, TemplateService

router = APIRouter()


def _with_utc_datetimes(payload: dict[str, object]) -> dict[str, object]:
    return normalize_datetime_values(payload)


def _error(error: TemplateInputError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code, content={"code": error.code, "detail": str(error)}
    )


@router.get("/templates/latest", response_model=None)
def latest_template(
    session: Annotated[Session, Depends(get_database_session)],
) -> dict[str, object] | JSONResponse:
    service = TemplateService(session)
    try:
        path = service.resolve_latest_draft()
        record = next((item for item in service.list() if item.follow_latest), None)
        if record is not None:
            record = service.refresh(record.id)
        else:
            record = next(
                (item for item in service.list() if item.source_path == service._normalized(path)),
                None,
            )
    except TemplateInputError as error:
        return _error(error)
    if record is None:
        return JSONResponse(
            status_code=404,
            content={
                "code": "latest_template_not_imported",
                "detail": "Latest project has not been imported.",
            },
        )
    return _with_utc_datetimes(service.detail(record.id))


@router.get("/templates", response_model=TemplateListResponse)
def list_templates(
    session: Annotated[Session, Depends(get_database_session)],
) -> TemplateListResponse:
    service = TemplateService(session)
    return TemplateListResponse(items=[service.summary(item) for item in service.list()])


@router.post("/templates/discover", response_model=TemplateDiscoveryResponse)
def discover_templates(
    session: Annotated[Session, Depends(get_database_session)],
) -> TemplateDiscoveryResponse:
    service = TemplateService(session)
    return TemplateDiscoveryResponse(**service.discover_result())


@router.post("/templates/import", status_code=201, response_model=None)
def import_template(
    payload: TemplateImportRequest, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object] | JSONResponse:
    try:
        service = TemplateService(session)
        template = service.import_draft(payload.draft_path, payload.name, payload.follow_latest)
        return _with_utc_datetimes(service.detail(template.id))
    except TemplateInputError as error:
        return _error(error)


@router.post("/templates/capture", status_code=201, response_model=None)
def capture_template(
    payload: TemplateCaptureRequest, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object] | JSONResponse:
    try:
        service = TemplateService(session)
        template = service.capture(
            payload.draft_path, payload.name, payload.mapping, payload.set_default
        )
        return _with_utc_datetimes(service.detail(template.id))
    except TemplateInputError as error:
        return _error(error)


@router.get("/templates/{template_id}", response_model=None)
def get_template(
    template_id: str, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object] | JSONResponse:
    try:
        return _with_utc_datetimes(TemplateService(session).detail(template_id))
    except TemplateInputError as error:
        return _error(error)


@router.put("/templates/{template_id}/mapping", response_model=None)
def update_mapping(
    template_id: str,
    payload: TemplateMappingRequest,
    session: Annotated[Session, Depends(get_database_session)],
) -> dict[str, object] | JSONResponse:
    try:
        service = TemplateService(session)
        service.update_mapping(template_id, payload.model_dump(exclude_unset=True))
        return _with_utc_datetimes(service.detail(template_id))
    except TemplateInputError as error:
        return _error(error)


@router.post("/templates/{template_id}/refresh", response_model=None)
def refresh_template(
    template_id: str, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object] | JSONResponse:
    try:
        service = TemplateService(session)
        service.refresh(template_id)
        return _with_utc_datetimes(service.detail(template_id))
    except TemplateInputError as error:
        return _error(error)


@router.post("/templates/{template_id}/default", response_model=None)
def set_default_template(
    template_id: str, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, object] | JSONResponse:
    try:
        service = TemplateService(session)
        service.set_default(template_id)
        return _with_utc_datetimes(service.detail(template_id))
    except TemplateInputError as error:
        return _error(error)


@router.delete("/templates/{template_id}", response_model=None)
def delete_template(
    template_id: str, session: Annotated[Session, Depends(get_database_session)]
) -> dict[str, str] | JSONResponse:
    try:
        TemplateService(session).delete(template_id)
        return {"status": "deleted"}
    except TemplateInputError as error:
        return _error(error)


@router.get("/templates/{template_id}/cover", response_model=None)
def get_template_cover(
    template_id: str, session: Annotated[Session, Depends(get_database_session)]
) -> FileResponse | JSONResponse:
    try:
        cover = TemplateService(session).cover_path(template_id)
        return FileResponse(cover, media_type="image/jpeg")
    except TemplateInputError as error:
        return _error(error)
