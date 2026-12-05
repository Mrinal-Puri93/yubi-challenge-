"""ORM models for Phase 9 async worker task tracking and Dead-Letter Queue (DLQ)."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import DateTime, Float, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class TaskJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks asynchronous Celery worker tasks across transcription, safety, and invariants."""

    __tablename__ = "task_jobs"
    __table_args__ = (
        Index("ix_task_jobs_queue_status_created", "queue_name", "status", "created_at"),
        Index("ix_task_jobs_call_task", "call_id", "task_name"),
    )

    celery_task_id: Mapped[Optional[str]] = mapped_column(
        String(120), nullable=True, unique=True, index=True
    )
    queue_name: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    call_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="queued", index=True
    )  # queued | running | retrying | completed | dead_lettered
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    worker_hostname: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    queue_wait_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    processing_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    result_json: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    enqueued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class DeadLetterTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores tasks that exhausted retries and were routed to the Dead-Letter Queue."""

    __tablename__ = "dead_letter_tasks"
    __table_args__ = (
        Index("ix_dlq_status_failed", "status", "failed_at"),
        Index("ix_dlq_queue_status", "original_queue", "status"),
    )

    task_job_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    original_queue: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(120), nullable=False)
    call_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    error_type: Mapped[str] = mapped_column(String(120), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    traceback_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_review", index=True
    )  # pending_review | requeued | resolved
    requeued_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
