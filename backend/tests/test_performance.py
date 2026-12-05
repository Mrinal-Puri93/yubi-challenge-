"""Automated tests for Phase 9 queues, retries, DLQ, pooling, indexes, rate limits, and metrics."""

import time

from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import Session, sessionmaker

from app.core.metrics import metrics_store
from app.core.rate_limiter import rate_limiter
from app.models.performance import DeadLetterTask, TaskJob
from app.workers.base_task import worker_session_override
from app.workers.celery_app import celery_app, compute_backoff_seconds
from app.workers.dlq_tasks import reset_simulated_failures, resilient_recovery_task


def test_celery_queue_routing_and_exponential_backoff() -> None:
    """Verify separate queues for transcription, safety, invariants, and dead_letter + backoff math."""
    queue_names = {q.name for q in celery_app.conf.task_queues}
    assert {"transcription", "safety", "invariants", "dead_letter"}.issubset(queue_names)
    assert (
        celery_app.conf.task_routes["app.workers.transcription_tasks.*"]["queue"]
        == "transcription"
    )
    assert celery_app.conf.task_routes["app.workers.safety_tasks.*"]["queue"] == "safety"
    assert (
        celery_app.conf.task_routes["app.workers.invariant_tasks.*"]["queue"]
        == "invariants"
    )

    assert compute_backoff_seconds(0, base_seconds=2, max_seconds=60) == 2
    assert compute_backoff_seconds(1, base_seconds=2, max_seconds=60) == 4
    assert compute_backoff_seconds(2, base_seconds=2, max_seconds=60) == 8
    assert compute_backoff_seconds(10, base_seconds=2, max_seconds=60) == 60


def test_composite_performance_indexes_exist(db_session: Session) -> None:
    """Confirm composite indexes for high-frequency queries exist in the schema."""
    inspector = inspect(db_session.get_bind())
    calls_indexes = {ix["name"] for ix in inspector.get_indexes("calls")}
    safety_indexes = {ix["name"] for ix in inspector.get_indexes("safety_violations")}
    inv_indexes = {
        ix["name"] for ix in inspector.get_indexes("invariant_verification_results")
    }
    alert_indexes = {ix["name"] for ix in inspector.get_indexes("monitoring_alerts")}

    assert "ix_calls_status_created_at" in calls_indexes
    assert "ix_safety_viol_sev_cat_eval" in safety_indexes
    assert "ix_inv_res_call_inv_verified" in inv_indexes
    assert "ix_mon_alerts_status_sev_triggered" in alert_indexes


def test_pipeline_dispatch_separates_safety_and_invariant_queues(
    client: TestClient,
) -> None:
    """Dispatch a call to separate safety and invariant Celery queues and verify metrics."""
    metrics_store.reset()
    rate_limiter.reset()

    submit_res = client.post(
        "/api/v1/calls/transcribe",
        json={
            "title": "Queue Dispatch Verification Call",
            "agent_name": "VG-Support-Pro",
            "manual_text": "[00:00] Agent: Please verify your OTP code 449911.",
        },
    )
    assert submit_res.status_code == 200
    call_id = submit_res.json()["id"]

    pipe_res = client.post(
        f"/api/v1/performance/pipeline/{call_id}",
        json={"run_safety": True, "run_invariants": True, "run_llm": False, "run_rag": False},
    )
    assert pipe_res.status_code == 202
    body = pipe_res.json()
    assert len(body["dispatched_jobs"]) == 2
    queues = {job["queue_name"]: job for job in body["dispatched_jobs"]}
    assert "safety" in queues
    assert "invariants" in queues
    assert queues["safety"]["status"] == "completed"
    assert queues["invariants"]["status"] == "completed"

    metrics_res = client.get("/api/v1/performance/metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["requests"]["latency_ms"]["p95_ms"] >= 0.0
    assert metrics["queues"]["safety"]["completed"] >= 1
    assert metrics["queues"]["invariants"]["completed"] >= 1

    prom_res = client.get("/api/v1/performance/metrics/prometheus")
    assert prom_res.status_code == 200
    assert "voiceguard_http_requests_total" in prom_res.text


def test_worker_retry_recovery_and_dlq_requeue(
    client: TestClient, db_session: Session
) -> None:
    """Verify transient failure recovers via retries and exhausted failures go to DLQ & requeue."""
    reset_simulated_failures()
    session_factory = sessionmaker(
        bind=db_session.get_bind(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    # Case 1: Transient failure (2 failures < max_retries=3) -> recovers automatically on attempt 3
    recoverable_job = TaskJob(
        celery_task_id="rec-task-1",
        queue_name="dead_letter",
        task_name="app.workers.dlq_tasks.resilient_recovery_task",
        status="queued",
        attempt_count=0,
        max_retries=3,
        payload_json={"scenario_key": "transient-recover", "fail_times": 2},
    )
    db_session.add(recoverable_job)
    db_session.commit()

    with worker_session_override(session_factory):
        res = resilient_recovery_task.apply(
            kwargs={
                "scenario_key": "transient-recover",
                "fail_times": 2,
                "task_job_id": str(recoverable_job.id),
            },
            task_id="rec-task-1",
        )
    assert res.successful()
    assert res.result["recovered_on_attempt"] == 3

    job_check = client.get(f"/api/v1/performance/jobs/{recoverable_job.id}")
    assert job_check.status_code == 200
    assert job_check.json()["status"] == "completed"

    # Case 2: Persistent failure (5 failures > max_retries=3) -> moved to Dead-Letter Queue, then requeued
    exhausted_job = TaskJob(
        celery_task_id="dlq-task-1",
        queue_name="dead_letter",
        task_name="app.workers.dlq_tasks.resilient_recovery_task",
        status="queued",
        attempt_count=0,
        max_retries=3,
        payload_json={"scenario_key": "dlq-exhaust", "fail_times": 5},
    )
    db_session.add(exhausted_job)
    db_session.commit()

    with worker_session_override(session_factory):
        failed_res = resilient_recovery_task.apply(
            kwargs={
                "scenario_key": "dlq-exhaust",
                "fail_times": 5,
                "task_job_id": str(exhausted_job.id),
            },
            task_id="dlq-task-1",
        )
    assert failed_res.failed()

    dlq_res = client.get("/api/v1/performance/dlq?status=pending_review")
    assert dlq_res.status_code == 200
    items = dlq_res.json()
    assert len(items) == 1
    dlq_id = items[0]["id"]
    assert items[0]["error_type"] == "TransientWorkerError"

    # Requeue DLQ item -> clears fail_times and resolves cleanly
    requeue_res = client.post(f"/api/v1/performance/dlq/{dlq_id}/requeue")
    assert requeue_res.status_code == 200
    requeued = requeue_res.json()
    assert requeued["dlq_item"]["status"] == "resolved"
    assert requeued["requeued_job"]["status"] == "completed"


def test_api_rate_limiter_enforces_429_and_headers(
    client: TestClient, test_settings
) -> None:
    """Verify API rate limiter returns X-RateLimit headers and 429 when burst is exhausted."""
    rate_limiter.reset()
    test_settings.rate_limit_enabled = True
    test_settings.rate_limit_burst = 3
    test_settings.rate_limit_requests_per_minute = 1

    statuses = []
    for _ in range(5):
        resp = client.get(
            "/api/v1/calls",
            headers={"X-RateLimit-Client": "rate-limit-test-client"},
        )
        statuses.append(resp.status_code)

    assert statuses[:3] == [200, 200, 200]
    assert 429 in statuses[3:]

    # Rate limit response includes standard headers & structured error envelope
    blocked = client.get(
        "/api/v1/calls",
        headers={"X-RateLimit-Client": "rate-limit-test-client"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    rate_limiter.reset()
