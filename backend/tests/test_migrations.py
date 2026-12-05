from alembic.config import Config
from sqlalchemy import inspect, text

from alembic import command
from app.database import engine


def test_worker_recovery_migration_skips_columns_already_present() -> None:
    config = Config("alembic.ini")
    existing_columns = {column["name"] for column in inspect(engine).get_columns("jobs")}
    assert "candidate_path" in existing_columns
    assert "cancel_requested" in existing_columns
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE alembic_version SET version_num = '0006_job_draft_and_verified_output'")
        )

    command.upgrade(config, "head")

    column_names = {column["name"] for column in inspect(engine).get_columns("jobs")}
    assert "candidate_path" in column_names
    assert "cancel_requested" in column_names
