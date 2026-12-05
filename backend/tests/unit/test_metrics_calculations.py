"""Pure unit tests for benchmark classification, precision/recall/F1, and latency percentiles."""

import pytest

from app.core.metrics import PerformanceMetricsStore, summarize_samples
from app.services.evaluation.metrics import (
    SamplePredictionOutcome,
    classify_sample,
    compute_benchmark_metrics,
)
from app.services.performance_service import format_prometheus_metrics

pytestmark = pytest.mark.unit


def test_benchmark_metrics_and_zero_division_safety() -> None:
    """Verify exact TP/FP/TN/FN metric calculations and empty-input zero handling."""
    assert classify_sample(True, True) == "TP"
    assert classify_sample(False, True) == "FP"
    assert classify_sample(False, False) == "TN"
    assert classify_sample(True, False) == "FN"

    m = compute_benchmark_metrics(
        [
            SamplePredictionOutcome(True, True, 5, 0, 10.0),
            SamplePredictionOutcome(True, True, 4, 1, 20.0),
            SamplePredictionOutcome(False, True, 3, 2, 30.0),
            SamplePredictionOutcome(False, False, 5, 0, 40.0),
        ]
    )
    assert m.precision == 0.6667
    assert m.recall == 1.0
    assert m.f1_score == 0.8
    assert m.false_positive_rate == 0.5
    assert m.false_negative_rate == 0.0
    assert m.avg_latency_ms == 25.0

    empty = compute_benchmark_metrics([])
    assert empty.precision == 0.0
    assert empty.f1_score == 0.0
    assert empty.invariant_pass_rate == 100.0


def test_performance_store_percentiles_and_prometheus_format() -> None:
    """Verify rolling latency p50/p95/p99 interpolation and Prometheus text output."""
    summary = summarize_samples([10.0, 20.0, 30.0, 40.0, 100.0])
    assert summary["count"] == 5
    assert summary["p50_ms"] == 30.0
    assert summary["p95_ms"] == 88.0
    assert summary["max_ms"] == 100.0

    store = PerformanceMetricsStore()
    store.record_http_request("POST", "/calls/upload", 201, 25.0)
    store.record_http_request("GET", "/calls", 500, 75.0)
    store.record_db_query(15.0)
    store.record_queue_completed("safety", 42.0, 5.0)
    snap = store.snapshot()

    assert snap["requests"]["total"] == 2
    assert snap["requests"]["server_errors_5xx"] == 1
    assert snap["requests"]["error_rate"] == 0.5
    assert snap["queues"]["safety"]["completed"] == 1

    prom = format_prometheus_metrics(snap)
    assert "voiceguard_http_requests_total 2" in prom
    assert 'voiceguard_queue_completed_total{queue="safety"} 1' in prom
