from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.integrations.capcut.discovery import list_presets
from app.services.templates import TemplateService

router = APIRouter()


@router.get("/capcut/status")
def capcut_status(session: Annotated[Session, Depends(get_database_session)]) -> dict[str, object]:
    return TemplateService(session).capcut_status()


@router.get("/capcut/presets")
def capcut_presets() -> dict[str, object]:
    return list_presets()
