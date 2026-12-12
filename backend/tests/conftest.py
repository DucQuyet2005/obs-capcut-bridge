import json
import os
import shutil
import tempfile
from pathlib import Path

TEST_ROOT = Path(tempfile.mkdtemp(prefix="occb-tests-"))
os.environ["OCCB_OBS_ENABLED"] = "false"
os.environ["OCCB_DRAFT_WATCH_SECONDS"] = "0"
os.environ["OCCB_CAPCUT_EXE_CACHE"] = "off"
os.environ["OCCB_DATABASE_URL"] = f"sqlite:///{(TEST_ROOT / 'test.db').as_posix()}"
os.environ["OCCB_RECORDING_DIRS"] = json.dumps([str(TEST_ROOT / "recordings")])
os.environ["OCCB_TEMPLATES_STORAGE_DIR"] = str(TEST_ROOT / "templates")
os.environ["OCCB_CAPCUT_OUTPUT_DIR"] = str(TEST_ROOT / "exports")
os.environ["APPDATA"] = str(TEST_ROOT / "appdata")


import pytest
from alembic.config import Config
from sqlalchemy import delete

from alembic import command
from app.database import SessionLocal
from app.models import (
    ApplicationSettingRecord,
    DraftObservationRecord,
    JobRecord,
    RecordingRecord,
    TemplateRecord,
    TemplateSuggestionRecord,
    TemplateVersionRecord,
)


@pytest.fixture(autouse=True)
def isolated_database() -> None:
    command.upgrade(Config("alembic.ini"), "head")
    with SessionLocal() as session:
        session.execute(delete(ApplicationSettingRecord))
        session.execute(delete(TemplateSuggestionRecord))
        session.execute(delete(DraftObservationRecord))
        session.execute(delete(TemplateVersionRecord))
        session.execute(delete(TemplateRecord))
        session.execute(delete(RecordingRecord))
        session.execute(delete(JobRecord))
        session.commit()
    shutil.rmtree(TEST_ROOT / "templates", ignore_errors=True)
    yield
