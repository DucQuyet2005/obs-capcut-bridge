from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import get_database_session
from app.services.export_settings import ExportFolderError, get_export_folder, save_export_folder

router = APIRouter()


class ExportSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    output_dir: str = Field(min_length=1, max_length=2048)


@router.get("/settings/export", response_model=ExportSettings)
def read_export_settings(
    session: Annotated[Session, Depends(get_database_session)],
) -> ExportSettings:
    return ExportSettings(output_dir=get_export_folder(session))


@router.put("/settings/export", response_model=ExportSettings)
def update_export_settings(
    payload: ExportSettings,
    session: Annotated[Session, Depends(get_database_session)],
) -> ExportSettings | JSONResponse:
    try:
        return ExportSettings(output_dir=save_export_folder(session, payload.output_dir))
    except ExportFolderError as exc:
        return JSONResponse(
            status_code=422, content={"code": "export_folder_invalid", "detail": str(exc)}
        )
    except SQLAlchemyError:
        session.rollback()
        return JSONResponse(
            status_code=503,
            content={"code": "settings_save_failed", "detail": "Could not save the export folder."},
        )
