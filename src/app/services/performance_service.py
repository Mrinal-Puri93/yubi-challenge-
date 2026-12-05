"""Service orchestration for Celery worker dispatch, DLQ recovery, and performance metrics."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.core.metrics import metrics_store
from app.db.session import get_pool_stats
from app.models.performance import DeadLetterTask, TaskJob
from app.schemas.performance import (
    DeadLetterRequeueResponse,
    DeadLetterTaskResponse,
    PipelineDispatchRequest,
    PipelineDispatchResponse,
    TaskJobResponse,
)
from app.services.call_service import get_call_or_404
from app.workers.base_task import worker_session_override
from app.workers.celery_app import celery_app
from app.workers.invariant_tasks import verify_invariants_task
from app.workers.safety_tasks import evaluate_safety_task
from app.workers.transcription_tasks import transcribe_call_task


def _dispatch_task_to_queue(
    db: Session,
    *,
    task_fn: Any,
    queue_name: str,
    task_name: str,
    call_id: Optional[uuid.UUID],
    kwargs: dict[str, Any],
    settings: Settings,
) -> TaskJob:
    """Create a TaskJob record and dispatch the task onto its dedicated Celery queue."""
    job_id = uuid.uuid4()
    celery_id = str(uuid.uuid4())
    job = TaskJob(
        id=job_id,
        celery_task_id=celery_id,
        queue_name=queue_name,
        task_name=task_name,
        call_id=call_id,
        status="queued",
        attempt_count=0,
        max_retries=settings.celery_max_retries,
        payload_json={k: v for k, v in kwargs.items()},
        enqueued_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    metrics_store.record_queue_enqueued(queue_name)

    full_kwargs = {**kwargs, "task_job_id": str(job.id)}
    caller_factory = sessionmaker(
        bind=db.get_bind(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    if settings.celery_task_always_eager or celery_app.conf.task_always_eager:
        # Release the outer HTTP DB session connection back to the pool before
        # running eager worker tasks so nested session checkouts cannot deadlock the pool.
        db.commit()
        db.close()
        with worker_session_override(caller_factory):
            task_fn.apply(kwargs=full_kwargs, task_id=celery_id)
    else:
        task_fn.apply_async(
            kwargs=full_kwargs,
            task_id=celery_id,
            queue=queue_name,
            routing_key=queue_name,
        )

    refreshed = db.scalar(
        select(TaskJob)
        .where(TaskJob.id == job_id)
        .execution_options(populate_existing=True)
    )
    return refreshed or job


def dispatch_transcription_job(
    db: Session,
    call_id: uuid.UUID,
    settings: Settings,
    *,
    language: Optional[str] = None,
    model_size: Optional[str] = None,
) -> TaskJob:
    """Enqueue audio transcription onto the dedicated 'transcription' Celery queue."""
    return _dispatch_task_to_queue(
        db,
        task_fn=transcribe_call_task,
        queue_name="transcription",
        task_name="app.workers.transcription_tasks.transcribe_call_task",
        call_id=call_id,
        kwargs={
            "call_id": str(call_id),
            "language": language,
            "model_size": model_size,
        },
        settings=settings,
    )


def dispatch_evaluation_pipeline(
    db: Session,
    call_id: uuid.UUID,
    payload: PipelineDispatchRequest,
    settings: Settings,
) -> PipelineDispatchResponse:
    """Dispatch safety evaluation and invariant verification to separate worker queues."""
    call = get_call_or_404(db, call_id)
    if call.transcript is None or not call.transcript.full_text.strip():
        raise BadRequestException(
            f"Call '{call_id}' requires a transcript before dispatching safety/invariant workers."
        )

    jobs: list[TaskJob] = []
    if payload.run_safety:
        safety_job = _dispatch_task_to_queue(
            db,
            task_fn=evaluate_safety_task,
            queue_name="safety",
            task_name="app.workers.safety_tasks.evaluate_safety_task",
            call_id=call.id,
            kwargs={
                "call_id": str(call.id),
                "run_llm": payload.run_llm,
                "run_rag": payload.run_rag,
            },
            settings=settings,
        )
        jobs.append(safety_job)

    if payload.run_invariants:
        inv_job = _dispatch_task_to_queue(
            db,
            task_fn=verify_invariants_task,
            queue_name="invariants",
            task_name="app.workers.invariant_tasks.verify_invariants_task",
            call_id=call.id,
            kwargs={"call_id": str(call.id)},
            settings=settings,
        )
        jobs.append(inv_job)

    return PipelineDispatchResponse(
        call_id=call.id,
        celery_eager_mode=bool(
            settings.celery_task_always_eager or celery_app.conf.task_always_eager
        ),
        dispatched_jobs=[TaskJobResponse.model_validate(j) for j in jobs],
    )


def list_task_jobs(
    db: Session,
    *,
    queue_name: Optional[str] = None,
    status: Optional[str] = None,
    call_id: Optional[uuid.UUID] = None,
    limit: int = 50,
) -> list[TaskJobResponse]:
    """List async worker jobs ordered by newest first."""
    stmt = select(TaskJob).execution_options(populate_existing=True)
    if queue_name:
        stmt = stmt.where(TaskJob.queue_name == queue_name)
    if status:
        stmt = stmt.where(TaskJob.status == status)
    if call_id:
        stmt = stmt.where(TaskJob.call_id == call_id)
    rows = list(db.scalars(stmt.order_by(TaskJob.created_at.desc()).limit(limit)))
    return [TaskJobResponse.model_validate(r) for r in rows]


def get_task_job(db: Session, job_id: uuid.UUID) -> TaskJobResponse:
    """Fetch a single TaskJob or raise NotFoundException."""
    job = db.scalar(
        select(TaskJob)
        .where(TaskJob.id == job_id)
        .execution_options(populate_existing=True)
    )
    if job is None:
        raise NotFoundException(f"TaskJob '{job_id}' not found.")
    return TaskJobResponse.model_validate(job)


def list_dlq_items(
    db: Session,
    *,
    status: Optional[str] = None,
    limit: int = 50,
) -> list[DeadLetterTaskResponse]:
    """List Dead-Letter Queue items persisted in PostgreSQL."""
    stmt = select(DeadLetterTask).execution_options(populate_existing=True)
    if status:
        stmt = stmt.where(DeadLetterTask.status == status)
    rows = list(db.scalars(stmt.order_by(DeadLetterTask.failed_at.desc()).limit(limit)))
    return [DeadLetterTaskResponse.model_validate(r) for r in rows]


def requeue_dlq_item(
    db: Session,
    dlq_id: uuid.UUID,
    settings: Settings,
) -> DeadLetterRequeueResponse:
    """Re-dispatch a failed Dead-Letter Queue task onto its original worker queue."""
    item = db.get(DeadLetterTask, dlq_id)
    if item is None:
        raise NotFoundException(f"DeadLetterTask '{dlq_id}' not found.")

    task_map = {
        "app.workers.transcription_tasks.transcribe_call_task": (
            transcribe_call_task,
            "transcription",
        ),
        "app.workers.safety_tasks.evaluate_safety_task": (
            evaluate_safety_task,
            "safety",
        ),
        "app.workers.invariant_tasks.verify_invariants_task": (
            verify_invariants_task,
            "invariants",
        ),
    }

    target = task_map.get(item.task_name)
    if target is None:
        # Handle resilient_recovery_task cleanly when requeuing diagnostic/failure-recovery items
        from app.workers.dlq_tasks import resilient_recovery_task

        if item.task_name == "app.workers.dlq_tasks.resilient_recovery_task":
            target = (resilient_recovery_task, "dead_letter")
        else:
            raise BadRequestException(
                f"Cannot requeue unsupported task type '{item.task_name}'."
            )

    task_fn, queue_name = target
    payload = dict(item.payload_json or {})
    if "fail_times" in payload:
        payload["fail_times"] = 0

    target_task_name = item.task_name
    target_call_id = item.call_id

    item.status = "requeued"
    item.requeued_at = datetime.now(timezone.utc)
    db.commit()

    requeued_job = _dispatch_task_to_queue(
        db,
        task_fn=task_fn,
        queue_name=queue_name,
        task_name=target_task_name,
        call_id=target_call_id,
        kwargs=payload,
        settings=settings,
    )

    refreshed_item = db.scalar(
        select(DeadLetterTask)
        .where(DeadLetterTask.id == dlq_id)
        .execution_options(populate_existing=True)
    )
    if refreshed_item is not None and requeued_job.status == "completed":
        refreshed_item.status = "resolved"
        refreshed_item.resolved_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(refreshed_item)

    return DeadLetterRequeueResponse(
        dlq_item=DeadLetterTaskResponse.model_validate(refreshed_item or item),
        requeued_job=TaskJobResponse.model_validate(requeued_job),
    )


def get_performance_snapshot(db: Session, settings: Settings) -> dict[str, Any]:
    """Assemble live HTTP, DB pool, queue, DLQ, and worker concurrency telemetry."""
    snapshot = metrics_store.snapshot()
    snapshot["pool"] = get_pool_stats()

    dlq_pending = int(
        db.scalar(
            select(func.count(DeadLetterTask.id)).where(
                DeadLetterTask.status == "pending_review"
            )
        )
        or 0
    )
    jobs_total = int(db.scalar(select(func.count(TaskJob.id))) or 0)
    jobs_completed = int(
        db.scalar(
            select(func.count(TaskJob.id)).where(TaskJob.status == "completed")
        )
        or 0
    )
    jobs_dead_lettered = int(
        db.scalar(
            select(func.count(TaskJob.id)).where(TaskJob.status == "dead_lettered")
        )
        or 0
    )

    snapshot["workers"] = {
        "celery_eager_mode": bool(
            settings.celery_task_always_eager or celery_app.conf.task_always_eager
        ),
        "use_celery_queue": settings.use_celery_queue,
        "concurrency": {
            "transcription": settings.transcription_worker_concurrency,
            "safety": settings.safety_worker_concurrency,
            "invariants": settings.invariant_worker_concurrency,
            "dead_letter": settings.dlq_worker_concurrency,
        },
        "retry_policy": {
            "max_retries": settings.celery_max_retries,
            "backoff_base_seconds": settings.celery_retry_backoff_base_seconds,
            "backoff_max_seconds": settings.celery_retry_backoff_max_seconds,
            "prefetch_multiplier": settings.celery_worker_prefetch_multiplier,
        },
        "persisted_jobs": {
            "total": jobs_total,
            "completed": jobs_completed,
            "dead_lettered": jobs_dead_lettered,
            "dlq_pending_review": dlq_pending,
        },
    }
    snapshot["rate_limiting"] = {
        "enabled": settings.rate_limit_enabled,
        "requests_per_minute": settings.rate_limit_requests_per_minute,
        "burst": settings.rate_limit_burst,
        "upload_per_minute": settings.rate_limit_upload_per_minute,
    }
    return snapshot


def format_prometheus_metrics(snapshot: dict[str, Any]) -> str:
    """Format performance telemetry as Prometheus text exposition format."""
    req = snapshot["requests"]
    lat = req["latency_ms"]
    db = snapshot["database"]
    dbl = db["query_latency_ms"]
    lines = [
        "# HELP voiceguard_http_requests_total Total HTTP requests handled",
        "# TYPE voiceguard_http_requests_total counter",
        f"voiceguard_http_requests_total {req['total']}",
        "# HELP voiceguard_http_errors_total Total HTTP 5xx server errors",
        "# TYPE voiceguard_http_errors_total counter",
        f"voiceguard_http_errors_total {req['server_errors_5xx']}",
        "# HELP voiceguard_http_rate_limited_total Total HTTP 429 rate-limited requests",
        "# TYPE voiceguard_http_rate_limited_total counter",
        f"voiceguard_http_rate_limited_total {req['rate_limited_429']}",
        "# HELP voiceguard_http_latency_ms HTTP request latency percentiles in milliseconds",
        "# TYPE voiceguard_http_latency_ms gauge",
        f'voiceguard_http_latency_ms{{quantile="0.5"}} {lat["p50_ms"]}',
        f'voiceguard_http_latency_ms{{quantile="0.95"}} {lat["p95_ms"]}',
        f'voiceguard_http_latency_ms{{quantile="0.99"}} {lat["p99_ms"]}',
        "# HELP voiceguard_db_queries_total Total SQL queries executed",
        "# TYPE voiceguard_db_queries_total counter",
        f"voiceguard_db_queries_total {db['total_queries']}",
        "# HELP voiceguard_db_query_p95_ms Database query p95 latency in milliseconds",
        "# TYPE voiceguard_db_query_p95_ms gauge",
        f"voiceguard_db_query_p95_ms {dbl['p95_ms']}",
    ]
    for qname, qstats in snapshot.get("queues", {}).items():
        lines.append(
            f'voiceguard_queue_completed_total{{queue="{qname}"}} {qstats["completed"]}'
        )
        lines.append(
            f'voiceguard_queue_retried_total{{queue="{qname}"}} {qstats["retried"]}'
        )
        lines.append(
            f'voiceguard_queue_dead_letter_total{{queue="{qname}"}} {qstats["dead_lettered"]}'
        )
    return "\n".join(lines) + "\n"
