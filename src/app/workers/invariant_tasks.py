"""Separate Celery worker task for deterministic invariant verification."""

import time
from typing import Optional
import uuid

from app.core.config import get_settings
from app.services import invariant_service
from app.workers.base_task import (
    TransientWorkerError,
    VoiceGuardBaseTask,
    get_worker_session,
)
from app.workers.celery_app import celery_app, compute_backoff_seconds


@celery_app.task(
    bind=True,
    base=VoiceGuardBaseTask,
    name="app.workers.invariant_tasks.verify_invariants_task",
    max_retries=3,
)
def verify_invariants_task(
    self: VoiceGuardBaseTask,
    *,
    call_id: str,
    invariant_ids: Optional[list[str]] = None,
    task_job_id: Optional[str] = None,
) -> dict[str, object]:
    """Execute deterministic invariant checks inside the dedicated invariant worker queue."""
    self.queue_name = "invariants"
    settings = get_settings()
    wait_ms = self.mark_started(
        task_job_id, str(self.request.id), self.request.retries + 1
    )
    started = time.perf_counter()

    db = get_worker_session()
    try:
        parsed_ids = [uuid.UUID(i) for i in invariant_ids] if invariant_ids else None
        if parsed_ids is None and not invariant_service.list_invariants(
            db, active_only=True
        ):
            invariant_service.seed_default_invariants(db)
        batch = invariant_service.verify_call_invariants(
            db, uuid.UUID(call_id), invariant_ids=parsed_ids
        )
        processing_ms = (time.perf_counter() - started) * 1000.0
        result = {
            "call_id": call_id,
            "total_checked": batch.total_checked,
            "passed": batch.counts.get("PASS", 0),
            "failed": batch.counts.get("FAIL", 0),
        }
        self.mark_completed(
            task_job_id, str(self.request.id), result, processing_ms, wait_ms
        )
        return result
    except (TransientWorkerError, ConnectionError, TimeoutError) as exc:
        if self.request.retries < settings.celery_max_retries:
            countdown = (
                0
                if celery_app.conf.task_always_eager
                else compute_backoff_seconds(self.request.retries)
            )
            raise self.retry(exc=exc, countdown=countdown, max_retries=settings.celery_max_retries)
        raise
    finally:
        db.close()
