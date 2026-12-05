"""Pydantic schemas for Phase 9 queues, DLQ inspection, and performance telemetry."""

from datetime import datetime
from typing import Any, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class PipelineDispatchRequest(BaseModel):
    """Request to dispatch a call into separate Celery safety & invariant worker queues."""

    run_safety: bool = True
    run_invariants: bool = True
    run_llm: bool = False
    run_rag: bool = True


class TaskJobResponse(BaseModel):
    """Serialized asynchronous worker task state."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    celery_task_id: Optional[str] = None
    queue_name: str
    task_name: str
    call_id: Optional[uuid.UUID] = None
    status: str
    attempt_count: int
    max_retries: int
    worker_hostname: Optional[str] = None
    queue_wait_ms: Optional[float] = None
    processing_ms: Optional[float] = None
    result_json: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    enqueued_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class PipelineDispatchResponse(BaseModel):
    """Response when queuing a call into separate Celery worker queues."""

    call_id: uuid.UUID
    celery_eager_mode: bool
    dispatched_jobs: list[TaskJobResponse]


class DeadLetterTaskResponse(BaseModel):
    """Serialized Dead-Letter Queue item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_job_id: Optional[uuid.UUID] = None
    celery_task_id: Optional[str] = None
    original_queue: str
    task_name: str
    call_id: Optional[uuid.UUID] = None
    payload_json: dict[str, Any] = Field(default_factory=dict)
    error_type: str
    error_message: str
    traceback_excerpt: Optional[str] = None
    retry_count: int
    status: str
    requeued_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    failed_at: datetime


class DeadLetterRequeueResponse(BaseModel):
    """Outcome of requeuing a dead-letter task back into its target worker queue."""

    dlq_item: DeadLetterTaskResponse
    requeued_job: TaskJobResponse
