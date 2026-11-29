import json
import os
import tempfile
from pathlib import Path

TEST_ROOT = Path(tempfile.mkdtemp(prefix="occb-tests-"))
os.environ["OCCB_OBS_ENABLED"] = "false"
os.environ["OCCB_DATABASE_URL"] = f"sqlite:///{(TEST_ROOT / 'test.db').as_posix()}"
os.environ["OCCB_RECORDING_DIRS"] = json.dumps([str(TEST_ROOT / "recordings")])
os.environ["APPDATA"] = str(TEST_ROOT / "appdata")


import pytest
from alembic.config import Config
from sqlalchemy import delete

from alembic import command
from app.database import SessionLocal
from app.models import JobRecord, RecordingRecord


@pytest.fixture(autouse=True)
def isolated_database() -> None:
    command.upgrade(Config("alembic.ini"), "head")
    with SessionLocal() as session:
        session.execute(delete(RecordingRecord))
        session.execute(delete(JobRecord))
        session.commit()
    yield
