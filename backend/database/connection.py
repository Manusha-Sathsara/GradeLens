"""SQLAlchemy 2.0 database engine, DeclarativeBase, and session dependency."""
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from core.config import get_settings


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy 2.0 Engine compatible with SQLite and PostgreSQL."""
    raw_url = database_url or get_settings().DATABASE_URL
    url = _normalize_database_url(raw_url)
    is_sqlite = url.startswith("sqlite")

    if is_sqlite:
        eng = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            if ":memory:" not in url:
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

        return eng

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 DeclarativeBase for all ORM models."""


engine: Engine = build_engine()
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all_tables(target_engine: Engine | None = None) -> None:
    """Create all ORM tables (used in local SQLite dev and unit tests)."""
    import models.database_models  # noqa: F401

    Base.metadata.create_all(bind=target_engine or engine)


def test_connection(target_engine: Engine | None = None) -> bool:
    """Verify database connectivity."""
    try:
        with (target_engine or engine).connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
