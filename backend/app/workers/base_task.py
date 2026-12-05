"""Base Celery Task with lifecycle DB tracking, exponential backoff metadata, and DLQ capture."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import socket
import traceback
from typing import Any, Optional
import uuid

from celery import Task
import redis
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.metrics import metrics_store
from app.db.session import SessionLocal
from app.models.performance import DeadLetterTask, TaskJob

logger = get_logger(__name__)
DLQ_REDIS_LIST_KEY = "voiceguard:dlq"

_worker_session_factory_var: ContextVar[Optional[sessionmaker]] = ContextVar(
    "worker_session_factory", default=None
)


@contextmanager
def worker_session_override(factory: Optional[sessionmaker]):
    """Temporarily bind Celery eager execution to a caller's SQLAlchemy sessionmaker."""
    token = _worker_session_factory_var.set(factory)
    try:
        yield
    finally:
        _worker_session_factory_var.reset(token)


def get_worker_session() -> Session:
    """Open a DB session for a worker task using the bound or default sessionmaker."""
    factory = _worker_session_factory_var.get() or SessionLocal
    return factory()


def push_dlq_redis_best_effort(payload: dict[str, Any]) -> bool:
    """Push dead-letter record onto Redis list without failing DB persistence if Redis is down."""
    settings = get_settings()
    try:
        client = redis.Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )
        client.lpush(DLQ_REDIS_LIST_KEY, json.dumps(payload, default=str))
        client.ltrim(DLQ_REDIS_LIST_KEY, 0, 999)
        return True
    except Exception:
        return False


def _parse_uuid(value: Any) -> Optional[uuid.UUID]:
    if not value:
        return None
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except Exception:
        return None


def _get_job(db: Session, task_job_id: Any, celery_task_id: str) -> Optional[TaskJob]:
    job_uuid = _parse_uuid(task_job_id)
    if job_uuid is not None:
        job = db.get(TaskJob, job_uuid)
        if job is not None:
            return job
    return (
        db.query(TaskJob)
        .filter(TaskJob.celery_task_id == celery_task_id)
        .one_or_none()
    )


class TransientWorkerError(RuntimeError):
    """Recoverable error used for retryable upstream/worker failures."""


class VoiceGuardBaseTask(Task):
    """Celery Task base class implementing DB state updates and Dead-Letter Queue persistence."""

    abstract = True
    queue_name: str = "safety"

    def mark_started(
        self, task_job_id: Any, celery_task_id: str, attempt_count: int
    ) -> float:
        """Mark TaskJob as running and return computed queue_wait_ms."""
        now = datetime.now(timezone.utc)
        wait_ms = 0.0
        db = get_worker_session()
        try:
            job = _get_job(db, task_job_id, celery_task_id)
            if job is not None:
                enqueued_at = job.enqueued_at
                if enqueued_at.tzinfo is None:
                    enqueued_at = enqueued_at.replace(tzinfo=timezone.utc)
                wait_ms = max(0.0, round((now - enqueued_at).total_seconds() * 1000.0, 3))
                job.status = "running"
                job.attempt_count = max(job.attempt_count, attempt_count)
                job.worker_hostname = socket.gethostname()
                job.queue_wait_ms = wait_ms
                if job.started_at is None:
                    job.started_at = now
                db.commit()
        finally:
            db.close()
        return wait_ms

    def mark_completed(
        self,
        task_job_id: Any,
        celery_task_id: str,
        result_json: dict[str, Any],
        processing_ms: float,
        queue_wait_ms: float = 0.0,
    ) -> None:
        """Mark TaskJob completed and emit worker queue metrics."""
        now = datetime.now(timezone.utc)
        db = get_worker_session()
        try:
            job = _get_job(db, task_job_id, celery_task_id)
            if job is not None:
                job.status = "completed"
                job.processing_ms = round(processing_ms, 3)
                job.result_json = result_json
                job.error_message = None
                job.completed_at = now
                db.commit()
        finally:
            db.close()

        metrics_store.record_queue_completed(
            self.queue_name, processing_ms, queue_wait_ms
        )

    def on_retry(self, exc, task_id, args, kwargs, einfo) -> None:  # type: ignore[override]
        """Track retry status in DB and telemetry when Celery schedules an exponential backoff retry."""
        task_job_id = kwargs.get("task_job_id")
        db = get_worker_session()
        try:
            job = _get_job(db, task_job_id, str(task_id))
            if job is not None:
                job.status = "retrying"
                job.attempt_count = job.attempt_count + 1
                job.error_message = str(exc)
                db.commit()
        finally:
            db.close()

        metrics_store.record_queue_retry(self.queue_name)
        logger.warning(
            "Task %s[%s] on queue '%s' scheduled for retry: %s",
            self.name,
            task_id,
            self.queue_name,
            exc,
        )

    def on_failure(self, exc, task_id, args, kwargs, einfo) -> None:  # type: ignore[override]
        """Persist exhausted/failed tasks to DeadLetterTask table, Redis DLQ, and metrics."""
        task_job_id = kwargs.get("task_job_id")
        call_id = _parse_uuid(kwargs.get("call_id"))
        now = datetime.now(timezone.utc)
        tb_excerpt = "".join(traceback.format_exception_only(type(exc), exc))[:2000]

        db = get_worker_session()
        retry_count = 0
        resolved_job_id: Optional[uuid.UUID] = _parse_uuid(task_job_id)
        try:
            job = _get_job(db, task_job_id, str(task_id))
            if job is not None:
                resolved_job_id = job.id
                retry_count = job.attempt_count
                job.status = "dead_lettered"
                job.error_message = f"{type(exc).__name__}: {exc}"
                job.completed_at = now
                if call_id is None:
                    call_id = job.call_id

            dlq_entry = DeadLetterTask(
                task_job_id=resolved_job_id,
                celery_task_id=str(task_id),
                original_queue=self.queue_name,
                task_name=self.name or "unknown_task",
                call_id=call_id,
                payload_json={k: v for k, v in kwargs.items() if k != "task_job_id"},
                error_type=type(exc).__name__,
                error_message=str(exc),
                traceback_excerpt=tb_excerpt,
                retry_count=retry_count,
                status="pending_review",
                failed_at=now,
            )
            db.add(dlq_entry)
            db.commit()
            dlq_id = str(dlq_entry.id)
        finally:
            db.close()

        push_dlq_redis_best_effort(
            {
                "dlq_id": dlq_id,
                "celery_task_id": str(task_id),
                "queue": self.queue_name,
                "task_name": self.name,
                "call_id": str(call_id) if call_id else None,
                "error": str(exc),
                "failed_at": now.isoformat(),
            }
        )
        metrics_store.record_queue_dlq(self.queue_name)
        logger.error(
            "Task %s[%s] moved to Dead-Letter Queue (queue=%s, dlq_id=%s): %s",
            self.name,
            task_id,
            self.queue_name,
            dlq_id,
            exc,
        )
