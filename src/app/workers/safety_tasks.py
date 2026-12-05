"""Separate Celery worker task for 3-layer AI safety evaluation."""

import time
from typing import Optional
import uuid

from app.core.config import get_settings
from app.schemas.safety import SafetyEvaluateRequest
from app.services import safety_service
from app.workers.base_task import (
    TransientWorkerError,
    VoiceGuardBaseTask,
    get_worker_session,
)
from app.workers.celery_app import celery_app, compute_backoff_seconds


@celery_app.task(
    bind=True,
    base=VoiceGuardBaseTask,
    name="app.workers.safety_tasks.evaluate_safety_task",
    max_retries=3,
)
def evaluate_safety_task(
    self: VoiceGuardBaseTask,
    *,
    call_id: str,
    run_llm: bool = True,
    run_rag: bool = True,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    task_job_id: Optional[str] = None,
) -> dict[str, object]:
    """Run 3-layer safety evaluation inside the dedicated safety evaluation worker queue."""
    self.queue_name = "safety"
    settings = get_settings()
    wait_ms = self.mark_started(
        task_job_id, str(self.request.id), self.request.retries + 1
    )
    started = time.perf_counter()

    db = get_worker_session()
    try:
        payload = SafetyEvaluateRequest(
            run_llm=run_llm,
            run_rag=run_rag,
            provider=provider,
            model=model,
        )
        evaluation = safety_service.evaluate_call_safety(
            db, uuid.UUID(call_id), payload, settings
        )
        processing_ms = (time.perf_counter() - started) * 1000.0
        result = {
            "evaluation_id": str(evaluation.id),
            "call_id": call_id,
            "overall_risk": evaluation.overall_risk,
            "safety_score": evaluation.safety_score,
            "violations_count": len(evaluation.violations),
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
