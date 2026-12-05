"""Celery application configured with separate queues, retry policies, and DLQ routing."""

import random

from celery import Celery
from kombu import Exchange, Queue

from app.core.config import get_settings

settings = get_settings()

VOICEGUARD_EXCHANGE = Exchange("voiceguard", type="direct")
DLQ_EXCHANGE = Exchange("voiceguard_dlq", type="direct")

TASK_QUEUES = (
    Queue("transcription", VOICEGUARD_EXCHANGE, routing_key="transcription"),
    Queue("safety", VOICEGUARD_EXCHANGE, routing_key="safety"),
    Queue("invariants", VOICEGUARD_EXCHANGE, routing_key="invariants"),
    Queue("dead_letter", DLQ_EXCHANGE, routing_key="dead_letter"),
)

TASK_ROUTES = {
    "app.workers.transcription_tasks.*": {
        "queue": "transcription",
        "routing_key": "transcription",
    },
    "app.workers.safety_tasks.*": {
        "queue": "safety",
        "routing_key": "safety",
    },
    "app.workers.invariant_tasks.*": {
        "queue": "invariants",
        "routing_key": "invariants",
    },
    "app.workers.dlq_tasks.*": {
        "queue": "dead_letter",
        "routing_key": "dead_letter",
    },
}


def compute_backoff_seconds(
    retry_attempt: int,
    *,
    base_seconds: int | None = None,
    max_seconds: int | None = None,
    jitter: bool = False,
) -> int:
    """Compute bounded exponential backoff delay (2^attempt * base_seconds)."""
    cfg = get_settings()
    base = base_seconds if base_seconds is not None else cfg.celery_retry_backoff_base_seconds
    cap = max_seconds if max_seconds is not None else cfg.celery_retry_backoff_max_seconds
    delay = min(cap, max(1, base) * (2 ** max(0, retry_attempt)))
    if jitter and delay > 1:
        delay = max(1, int(delay * random.uniform(0.75, 1.0)))
    return int(delay)


def create_celery_app() -> Celery:
    """Instantiate and configure the Celery application for all worker roles."""
    cfg = get_settings()
    app = Celery(
        "voiceguard_workers",
        broker=cfg.celery_broker_url,
        backend=cfg.celery_result_backend,
        include=[
            "app.workers.transcription_tasks",
            "app.workers.safety_tasks",
            "app.workers.invariant_tasks",
            "app.workers.dlq_tasks",
        ],
    )
    app.conf.update(
        task_queues=TASK_QUEUES,
        task_routes=TASK_ROUTES,
        task_default_queue="safety",
        task_default_exchange="voiceguard",
        task_default_routing_key="safety",
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=cfg.celery_worker_prefetch_multiplier,
        task_soft_time_limit=cfg.celery_task_soft_time_limit,
        task_time_limit=cfg.celery_task_time_limit,
        broker_connection_retry_on_startup=True,
        result_expires=3600,
        task_always_eager=cfg.celery_task_always_eager,
        task_eager_propagates=False,
    )
    return app


celery_app = create_celery_app()
