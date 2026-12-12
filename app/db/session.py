from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


engine: Engine | None = None
SessionLocal: sessionmaker[Session] | None = None


def initialize_database(database_url: str) -> None:
    global engine, SessionLocal

    if engine is not None:
        return

    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
    )
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def close_database() -> None:
    global engine, SessionLocal

    if engine is not None:
        engine.dispose()
    engine = None
    SessionLocal = None


def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("Database is not initialized; FastAPI lifespan has not started.")

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()