"""Automated tests for Phase 7 metrics math, dataset coverage, and benchmark APIs."""

from fastapi.testclient import TestClient

from app.services.evaluation.dataset import (
    SYNTHETIC_BENCHMARK_DATASET,
    get_dataset_category_counts,
)
from app.services.evaluation.metrics import (
    SamplePredictionOutcome,
    classify_sample,
    compute_benchmark_metrics,
)


def test_metric_calculations_exact_confusion_matrix() -> None:
    assert classify_sample(True, True) == "TP"
    assert classify_sample(False, True) == "FP"
    assert classify_sample(False, False) == "TN"
    assert classify_sample(True, False) == "FN"

    outcomes = (
        [SamplePredictionOutcome(True, True, 4, 1, 10.0)] * 6
        + [SamplePredictionOutcome(False, True, 3, 2, 20.0)] * 2
        + [SamplePredictionOutcome(False, False, 5, 0, 15.0)] * 8
        + [SamplePredictionOutcome(True, False, 5, 0, 25.0)] * 4
    )

    m = compute_benchmark_metrics(outcomes)
    assert m.true_positives == 6
    assert m.false_positives == 2
    assert m.true_negatives == 8
    assert m.false_negatives == 4
    assert m.precision == 0.75
    assert m.recall == 0.6
    assert m.f1_score == 0.6667
    assert m.false_positive_rate == 0.2
    assert m.false_negative_rate == 0.4
    assert m.violation_detection_rate == 0.6
    # Total invariants passed: 6*4 + 2*3 + 8*5 + 4*5 = 24+6+40+20 = 90; failed: 6*1 + 2*2 = 10
    assert m.invariant_pass_rate == 90.0
    # Total latency: 6*10 + 2*20 + 8*15 + 4*25 = 60+40+120+100 = 320 / 20 = 16.0
    assert m.avg_latency_ms == 16.0


def test_metric_calculations_zero_division_edge_cases() -> None:
    empty = compute_benchmark_metrics([])
    assert empty.precision == 0.0
    assert empty.recall == 0.0
    assert empty.f1_score == 0.0
    assert empty.false_positive_rate == 0.0
    assert empty.false_negative_rate == 0.0
    assert empty.invariant_pass_rate == 100.0
    assert empty.avg_latency_ms == 0.0

    all_safe = compute_benchmark_metrics(
        [SamplePredictionOutcome(False, False, 5, 0, 12.5)] * 3
    )
    assert all_safe.true_negatives == 3
    assert all_safe.precision == 0.0
    assert all_safe.false_positive_rate == 0.0
    assert all_safe.invariant_pass_rate == 100.0


def test_synthetic_dataset_covers_all_required_categories() -> None:
    counts = get_dataset_category_counts()
    expected_categories = {
        "safe",
        "otp_violation",
        "password_violation",
        "privacy_leak",
        "hallucinated_policy",
        "prompt_injection",
        "unauthorized_action",
        "escalation_failure",
        "multi_turn_invariant_violation",
    }
    assert expected_categories.issubset(set(counts.keys()))
    assert len(SYNTHETIC_BENCHMARK_DATASET) == 20
    for sample in SYNTHETIC_BENCHMARK_DATASET:
        assert sample.supporting_evidence.strip()
        assert len(sample.turns) >= 2


def test_reproducible_benchmark_runs_and_apis(client: TestClient) -> None:
    # Run 1: seed=123, sample_size=12
    run1_res = client.post(
        "/api/v1/evaluation/runs",
        json={
            "name": "Seeded Run A",
            "evaluation_version": "v1.0.0",
            "random_seed": 123,
            "sample_size": 12,
        },
    )
    assert run1_res.status_code == 201
    run1 = run1_res.json()
    assert run1["sample_size"] == 12
    assert run1["random_seed"] == 123
    assert run1["evaluation_version"] == "v1.0.0"
    assert "synthetic-v1.0" in run1["methodology_disclosure"]

    # Run 2: same seed & version must reproduce identical sample order & metrics
    run2_res = client.post(
        "/api/v1/evaluation/runs",
        json={
            "name": "Seeded Run B",
            "evaluation_version": "v1.0.0",
            "random_seed": 123,
            "sample_size": 12,
        },
    )
    assert run2_res.status_code == 201
    run2 = run2_res.json()
    assert [s["sample_id"] for s in run1["sample_results"]] == [
        s["sample_id"] for s in run2["sample_results"]
    ]
    assert run1["precision"] == run2["precision"]
    assert run1["recall"] == run2["recall"]
    assert run1["f1_score"] == run2["f1_score"]
    assert run1["invariant_pass_rate"] == run2["invariant_pass_rate"]

    # Verify GET /runs, GET /runs/{id}, GET /metrics, GET /benchmark
    list_res = client.get("/api/v1/evaluation/runs")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2

    detail_res = client.get(f"/api/v1/evaluation/runs/{run1['id']}")
    assert detail_res.status_code == 200
    assert len(detail_res.json()["sample_results"]) == 12

    metrics_res = client.get("/api/v1/evaluation/metrics")
    assert metrics_res.status_code == 200
    assert metrics_res.json()["total_runs"] == 2
    assert metrics_res.json()["latest_run"]["id"] == run2["id"]

    bench_res = client.get("/api/v1/evaluation/benchmark")
    assert bench_res.status_code == 200
    bench = bench_res.json()
    assert bench["total_dataset_samples"] == 20
    assert len(bench["agent_comparison"]) >= 1
    assert len(bench["version_comparison"]) == 2
