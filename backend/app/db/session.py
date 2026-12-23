"""SQLAlchemy engine, session management, and SQLite foreign-key enforcement."""

from collections.abc import Generator
from functools import lru_cache
from pathlib import Path

from fastapi import Depends
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from backend.app.core.config import IS_VERCEL_SERVERLESS, Settings, get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    """Create parent directory for file-backed SQLite databases if needed."""
    if database_url.startswith("sqlite:///") and not database_url.endswith(":memory:"):
        raw_path = database_url.removeprefix("sqlite:///")
        db_path = Path(raw_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_engine(database_url: str) -> Engine:
    """Create and cache a SQLAlchemy engine for SQLite or serverless PostgreSQL."""
    _ensure_sqlite_parent_dir(database_url)
    if database_url.startswith("sqlite"):
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            if not database_url.endswith(":memory:"):
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

        return engine

    engine_kwargs: dict = {
        "future": True,
        "pool_pre_ping": True,
    }
    if IS_VERCEL_SERVERLESS:
        engine_kwargs["poolclass"] = NullPool
    return create_engine(database_url, **engine_kwargs)


@lru_cache
def get_session_factory(database_url: str) -> sessionmaker[Session]:
    """Return a cached sessionmaker bound to the configured database URL."""
    engine = get_engine(database_url)
    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


_initialized_urls: set[str] = set()


def init_db(database_url: str, *, force: bool = False) -> None:
    """Ensure all ORM tables exist for the configured database URL."""
    if not force and database_url in _initialized_urls:
        return
    import backend.app.db.models  # noqa: F401

    engine = get_engine(database_url)
    Base.metadata.create_all(bind=engine)
    _initialized_urls.add(database_url)


def get_db(
    settings: Settings = Depends(get_settings),
) -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session with automatic rollback on error."""
    init_db(settings.database_url)
    session_factory = get_session_factory(settings.database_url)
    db = session_factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
