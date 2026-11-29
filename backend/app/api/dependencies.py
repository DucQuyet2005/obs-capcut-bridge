from collections.abc import Generator

from sqlalchemy.orm import Session

from app.database import SessionLocal


def get_database_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
