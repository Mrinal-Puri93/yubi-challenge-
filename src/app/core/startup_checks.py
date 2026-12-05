"""Container startup readiness probes and concurrency-safe Alembic migration gate."""

import argparse
from pathlib import Path
import sys
import time

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.core.config import BACKEND_DIR, get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import engine, ping_database
from app.services.qdrant_service import ping_qdrant
from app.services.redis_service import ping_redis

logger = get_logger(__name__)

_ALEMBIC_ADVISORY_LOCK_ID = 948102


def wait_for_dependency(
    name: str,
    probe_fn,
    *,
    timeout_seconds: int = 60,
    interval_seconds: float = 2.0,
) -> None:
    """Poll a dependency readiness probe with meaningful structured logs until ready or timeout."""
    deadline = time.monotonic() + timeout_seconds
    attempt = 0
    while True:
        attempt += 1
        try:
            message = probe_fn()
            logger.info("Dependency '%s' ready (attempt %d): %s", name, attempt, message)
            return
        except Exception as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.error(
                    "Dependency '%s' failed readiness after %ds (%d attempts): %s",
                    name,
                    timeout_seconds,
                    attempt,
                    exc,
                )
                raise RuntimeError(
                    f"Startup readiness failed for {name}: {type(exc).__name__}: {exc}"
                ) from exc
            logger.warning(
                "Waiting for '%s' (attempt %d, %.1fs remaining): %s",
                name,
                attempt,
                remaining,
                exc,
            )
            time.sleep(min(interval_seconds, max(0.2, remaining)))


def _get_alembic_config() -> Config:
    cfg_path = Path(BACKEND_DIR) / "alembic.ini"
    cfg = Config(str(cfg_path))
    cfg.set_main_option("script_location", str(Path(BACKEND_DIR) / "alembic"))
    return cfg


def run_safe_migrations() -> None:
    """Run Alembic upgrade head guarded by a PostgreSQL advisory lock when supported."""
    alembic_cfg = _get_alembic_config()
    if engine.dialect.name == "postgresql":
        with engine.connect() as conn:
            logger.info("Acquiring PostgreSQL advisory lock for safe Alembic migration...")
            conn.execute(text("SELECT pg_advisory_lock(:id)"), {"id": _ALEMBIC_ADVISORY_LOCK_ID})
            try:
                command.upgrade(alembic_cfg, "head")
                logger.info("Alembic migrations verified at head cleanly.")
            finally:
                conn.execute(
                    text("SELECT pg_advisory_unlock(:id)"),
                    {"id": _ALEMBIC_ADVISORY_LOCK_ID},
                )
                conn.commit()
    else:
        command.upgrade(alembic_cfg, "head")
        logger.info("Alembic migrations verified at head.")


def wait_for_migrations_head(*, timeout_seconds: int = 60) -> None:
    """Wait until database alembic_version matches the codebase head revision."""
    alembic_cfg = _get_alembic_config()
    script = ScriptDirectory.from_config(alembic_cfg)
    expected_heads = set(script.get_heads())
    deadline = time.monotonic() + timeout_seconds

    while True:
        try:
            with engine.connect() as conn:
                rows = conn.execute(text("SELECT version_num FROM alembic_version")).fetchall()
                current = {r[0] for r in rows}
            if expected_heads.issubset(current):
                logger.info("Database schema matches Alembic head: %s", sorted(expected_heads))
                return
            raise RuntimeError(
                f"Schema not at head yet (current={sorted(current)}, expected={sorted(expected_heads)})"
            )
        except Exception as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.error("Timed out waiting for Alembic schema head: %s", exc)
                raise
            logger.warning("Waiting for Alembic migrations (%.1fs left): %s", remaining, exc)
            time.sleep(1.5)


def main() -> int:
    parser = argparse.ArgumentParser(description="VoiceGuard AI container startup readiness gate")
    parser.add_argument("--require-postgres", action="store_true")
    parser.add_argument("--require-redis", action="store_true")
    parser.add_argument("--require-qdrant", action="store_true")
    parser.add_argument("--run-migrations", action="store_true")
    parser.add_argument("--wait-migrations", action="store_true")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)

    if args.require_postgres:
        wait_for_dependency("postgres", ping_database, timeout_seconds=args.timeout)
    if args.require_redis:
        wait_for_dependency("redis", ping_redis, timeout_seconds=args.timeout)
    if args.require_qdrant:
        wait_for_dependency("qdrant", ping_qdrant, timeout_seconds=args.timeout)
    if args.run_migrations:
        run_safe_migrations()
    if args.wait_migrations:
        wait_for_migrations_head(timeout_seconds=args.timeout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
