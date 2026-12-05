"""SQLAlchemy engine, connection pooling, query telemetry, and FastAPI DB dependency."""

from collections.abc import Generator
import time
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.metrics import metrics_store

settings = get_settings()
metrics_store.slow_query_threshold_ms = settings.slow_query_threshold_ms


def _attach_engine_listeners(target_engine: Engine, *, is_sqlite: bool) -> None:
    """Attach query timing telemetry and SQLite concurrency pragmas."""
    if is_sqlite:

        @event.listens_for(target_engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    @event.listens_for(target_engine, "before_cursor_execute")
    def _before_cursor_execute(
        conn, _cursor, _statement, _parameters, _context, _executemany
    ) -> None:
        conn.info.setdefault("_query_start_time", []).append(time.perf_counter())

    @event.listens_for(target_engine, "after_cursor_execute")
    def _after_cursor_execute(
        conn, _cursor, _statement, _parameters, _context, _executemany
    ) -> None:
        stack = conn.info.get("_query_start_time")
        if stack:
            elapsed_ms = (time.perf_counter() - stack.pop()) * 1000.0
            metrics_store.record_db_query(elapsed_ms)


def _build_engine() -> Engine:
    url = settings.database_url
    if url.startswith("sqlite"):
        sqlite_engine = create_engine(
            url,
            connect_args={"check_same_thread": False, "timeout": 20.0},
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout,
            pool_recycle=settings.db_pool_recycle,
            pool_pre_ping=settings.db_pool_pre_ping,
        )
        _attach_engine_listeners(sqlite_engine, is_sqlite=True)
        return sqlite_engine

    pg_engine = create_engine(
        url,
        pool_pre_ping=settings.db_pool_pre_ping,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        connect_args={"connect_timeout": int(max(1, settings.health_check_timeout))},
    )
    _attach_engine_listeners(pg_engine, is_sqlite=False)
    return pg_engine


engine = _build_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provide a transactional database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ping_database() -> str:
    """Execute a lightweight connectivity query against the configured database."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return f"{engine.dialect.name} connection verified"


def get_pool_stats(target_engine: Engine | None = None) -> dict[str, Any]:
    """Return current SQLAlchemy connection pool saturation and configuration."""
    eng = target_engine or engine
    pool = eng.pool
    dialect_name = eng.dialect.name
    stats: dict[str, Any] = {
        "dialect": dialect_name,
        "pool_class": type(pool).__name__,
        "configured_pool_size": settings.db_pool_size,
        "configured_max_overflow": settings.db_max_overflow,
        "configured_pool_timeout": settings.db_pool_timeout,
        "configured_pool_recycle": settings.db_pool_recycle,
    }
    for attr in ("size", "checkedin", "checkedout", "overflow"):
        method = getattr(pool, attr, None)
        if callable(method):
            try:
                stats[attr] = int(method())
            except Exception:
                stats[attr] = None
    return stats
