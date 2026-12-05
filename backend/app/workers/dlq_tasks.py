"""Dead-letter queue handler and recoverable failure simulation tasks."""

import time
from typing import Optional

from app.core.config import get_settings
from app.core.logging import get_logger
from app.workers.base_task import TransientWorkerError, VoiceGuardBaseTask
from app.workers.celery_app import celery_app, compute_backoff_seconds

logger = get_logger(__name__)

# In-memory counter used by automated failure/recovery tests to simulate transient crashes.
_FAILURE_ATTEMPT_COUNTERS: dict[str, int] = {}


def reset_simulated_failures(key: Optional[str] = None) -> None:
    """Clear simulated transient worker failure counters."""
    if key is None:
        _FAILURE_ATTEMPT_COUNTERS.clear()
    else:
        _FAILURE_ATTEMPT_COUNTERS.pop(key, None)


@celery_app.task(
    bind=True,
    base=VoiceGuardBaseTask,
    name="app.workers.dlq_tasks.resilient_recovery_task",
    max_retries=3,
)
def resilient_recovery_task(
    self: VoiceGuardBaseTask,
    *,
    scenario_key: str,
    fail_times: int = 2,
    call_id: Optional[str] = None,
    task_job_id: Optional[str] = None,
) -> dict[str, object]:
    """Test/diagnostic task verifying exponential backoff recovery and DLQ exhaustion."""
    self.queue_name = "dead_letter"
    settings = get_settings()
    wait_ms = self.mark_started(
        task_job_id, str(self.request.id), self.request.retries + 1
    )
    started = time.perf_counter()

    seen = _FAILURE_ATTEMPT_COUNTERS.get(scenario_key, 0) + 1
    _FAILURE_ATTEMPT_COUNTERS[scenario_key] = seen

    if seen <= fail_times:
        exc = TransientWorkerError(
            f"Simulated worker failure attempt {seen}/{fail_times} for {scenario_key}"
        )
        if self.request.retries < settings.celery_max_retries:
            backoff_sec = compute_backoff_seconds(self.request.retries)
            countdown = 0 if celery_app.conf.task_always_eager else backoff_sec
            raise self.retry(
                exc=exc,
                countdown=countdown,
                max_retries=settings.celery_max_retries,
            )
        raise exc

    processing_ms = (time.perf_counter() - started) * 1000.0
    result = {
        "scenario_key": scenario_key,
        "recovered_on_attempt": seen,
        "fail_times": fail_times,
        "status": "recovered",
    }
    self.mark_completed(
        task_job_id, str(self.request.id), result, processing_ms, wait_ms
    )
    return result
