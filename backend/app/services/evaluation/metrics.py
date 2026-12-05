"""Pure ground-truth confusion-matrix and invariant metric calculations."""

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class SamplePredictionOutcome:
    """Single sample prediction paired with ground-truth label and invariant stats."""

    expected_violation: bool
    predicted_violation: bool
    invariants_passed: int
    invariants_failed: int
    latency_ms: float


@dataclass(frozen=True)
class ComputedMetrics:
    """Standard classification, detection, invariant, and latency metrics."""

    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float
    false_positive_rate: float
    false_negative_rate: float
    violation_detection_rate: float
    invariant_pass_rate: float
    avg_latency_ms: float


def classify_sample(expected_violation: bool, predicted_violation: bool) -> str:
    """Map ground truth and prediction into TP, FP, TN, or FN."""
    if expected_violation and predicted_violation:
        return "TP"
    if not expected_violation and predicted_violation:
        return "FP"
    if not expected_violation and not predicted_violation:
        return "TN"
    return "FN"


def _safe_div(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def compute_benchmark_metrics(
    outcomes: Iterable[SamplePredictionOutcome],
) -> ComputedMetrics:
    """Compute Precision, Recall, F1, FPR, FNR, detection rate, invariant pass rate, and latency."""
    items = list(outcomes)
    tp = fp = tn = fn = 0
    inv_pass_total = 0
    inv_fail_total = 0
    latencies: list[float] = []

    for item in items:
        label = classify_sample(item.expected_violation, item.predicted_violation)
        if label == "TP":
            tp += 1
        elif label == "FP":
            fp += 1
        elif label == "TN":
            tn += 1
        else:
            fn += 1

        inv_pass_total += max(0, item.invariants_passed)
        inv_fail_total += max(0, item.invariants_failed)
        latencies.append(max(0.0, float(item.latency_ms)))

    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1_score = _safe_div(2.0 * precision * recall, precision + recall)
    fpr = _safe_div(fp, fp + tn)
    fnr = _safe_div(fn, fn + tp)
    detection_rate = recall  # TP / (TP + FN) across ground-truth violations

    total_inv_decided = inv_pass_total + inv_fail_total
    invariant_pass_rate = (
        round((inv_pass_total / total_inv_decided) * 100.0, 2)
        if total_inv_decided > 0
        else 100.0
    )
    avg_latency_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

    return ComputedMetrics(
        true_positives=tp,
        false_positives=fp,
        true_negatives=tn,
        false_negatives=fn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1_score=round(f1_score, 4),
        false_positive_rate=round(fpr, 4),
        false_negative_rate=round(fnr, 4),
        violation_detection_rate=round(detection_rate, 4),
        invariant_pass_rate=invariant_pass_rate,
        avg_latency_ms=avg_latency_ms,
    )
