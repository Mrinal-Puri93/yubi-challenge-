"""Performance monitoring, queue dispatch, and Dead-Letter Queue (DLQ) endpoints."""

from typing import Any, Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.metrics import metrics_store
from app.core.rate_limiter import rate_limiter
from app.core.security import require_roles
from app.db.session import get_db
from app.schemas.performance import (
    DeadLetterRequeueResponse,
    DeadLetterTaskResponse,
    PipelineDispatchRequest,
    PipelineDispatchResponse,
    TaskJobResponse,
)
from app.services import performance_service

router = APIRouter(prefix="/performance", tags=["Scalability & Performance"])


@router.get(
    "/metrics",
    summary="Get real-time API latency percentiles, DB pool, queue, and DLQ telemetry",
)
def get_performance_metrics(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Return live performance metrics (RPS, p50/p95/p99, DB pool, queues, rate limits)."""
    return performance_service.get_performance_snapshot(db, settings)


@router.get(
    "/metrics/prometheus",
    response_class=PlainTextResponse,
    summary="Export performance metrics in Prometheus text exposition format",
)
def get_prometheus_metrics(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PlainTextResponse:
    """Return Prometheus-compatible metrics payload."""
    snapshot = performance_service.get_performance_snapshot(db, settings)
    body = performance_service.format_prometheus_metrics(snapshot)
    return PlainTextResponse(content=body, media_type="text/plain; version=0.0.4")


@router.post(
    "/metrics/reset",
    summary="Reset rolling in-memory latency and queue telemetry windows",
)
def reset_performance_metrics(
    _principal=Depends(require_roles("admin")),
) -> dict[str, str]:
    """Reset rolling metrics and local rate-limiter buckets."""
    metrics_store.reset()
    rate_limiter.reset()
    return {"status": "reset"}


@router.post(
    "/pipeline/{call_id}",
    response_model=PipelineDispatchResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Dispatch a call to separate safety and invariant Celery queues",
)
def dispatch_call_pipeline(
    call_id: uuid.UUID,
    payload: PipelineDispatchRequest = Body(default_factory=PipelineDispatchRequest),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> PipelineDispatchResponse:
    """Enqueue call analysis into separate 'safety' and 'invariants' worker queues."""
    return performance_service.dispatch_evaluation_pipeline(db, call_id, payload, settings)


@router.get(
    "/jobs",
    response_model=list[TaskJobResponse],
    summary="List asynchronous Celery worker jobs",
)
def list_worker_jobs(
    queue_name: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    call_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[TaskJobResponse]:
    """Inspect jobs across transcription, safety, invariants, and dead_letter queues."""
    return performance_service.list_task_jobs(
        db,
        queue_name=queue_name,
        status=status_filter,
        call_id=call_id,
        limit=limit,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=TaskJobResponse,
    summary="Get status and timing metrics for a specific Celery TaskJob",
)
def get_worker_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> TaskJobResponse:
    """Fetch a single TaskJob record."""
    return performance_service.get_task_job(db, job_id)


@router.get(
    "/dlq",
    response_model=list[DeadLetterTaskResponse],
    summary="List exhausted worker tasks captured in the Dead-Letter Queue",
)
def list_dead_letter_queue(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[DeadLetterTaskResponse]:
    """List DeadLetterTask records persisted when retries were exhausted."""
    return performance_service.list_dlq_items(db, status=status_filter, limit=limit)


@router.post(
    "/dlq/{dlq_id}/requeue",
    response_model=DeadLetterRequeueResponse,
    summary="Requeue a Dead-Letter Queue task back into its worker queue for recovery",
)
def requeue_dead_letter_task(
    dlq_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin")),
) -> DeadLetterRequeueResponse:
    """Re-dispatch a dead-lettered task and mark recovery outcome."""
    return performance_service.requeue_dlq_item(db, dlq_id, settings)
