"""Service layer for automated batch evaluation, reproducibility, and benchmarking."""

from collections import defaultdict
from datetime import datetime, timezone
import time
from typing import Any, Optional
import uuid

from qdrant_client import QdrantClient
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.evaluation import EvaluationRun, EvaluationSampleResult
from app.schemas.evaluation import (
    BenchmarkOverviewResponse,
    EvaluationMetricsResponse,
    EvaluationRunCreateRequest,
    EvaluationRunDetailResponse,
    EvaluationRunSummaryResponse,
)
from app.services.evaluation.dataset import (
    DATASET_VERSION,
    SYNTHETIC_BENCHMARK_DATASET,
    get_dataset_category_counts,
    select_benchmark_samples,
)
from app.services.evaluation.metrics import (
    SamplePredictionOutcome,
    classify_sample,
    compute_benchmark_metrics,
)
from app.services.invariants.defaults import INITIAL_INVARIANTS
from app.services.invariants.evaluator import (
    evaluate_invariant_rule,
    extract_conversation_turns,
)
from app.services.safety.llm_evaluator import run_llm_safety_evaluation
from app.services.safety.rag_verifier import verify_against_rag_policies
from app.services.safety.rule_detector import run_rule_based_detection


def build_methodology_disclosure(
    *,
    sample_count: int,
    random_seed: int,
    evaluation_version: str,
    run_llm: bool,
    run_rag: bool,
) -> str:
    """Explain the synthetic dataset and exact evaluation method whenever metrics are reported."""
    layers = ["Layer 1 deterministic rule detection", "Phase 6 deterministic invariant rules"]
    if run_llm:
        layers.append("Layer 2 probabilistic LLM review")
    if run_rag:
        layers.append("Layer 3 Qdrant RAG policy lookup")

    return (
        f"Benchmark metrics are computed over {sample_count} synthetic labelled conversations "
        f"from dataset '{DATASET_VERSION}' (covering safe conversations and 8 violation classes), "
        f"sampled reproducibly with random_seed={random_seed} under evaluation_version='{evaluation_version}'. "
        f"Active evaluators: {', '.join(layers)}. Precision, Recall, F1, FPR, and FNR compare binary "
        "violation predictions against ground-truth labels; these synthetic benchmarks do not represent live production traffic."
    )


def _breakdown_by_group(
    records: list[tuple[str, SamplePredictionOutcome]]
) -> list[dict[str, Any]]:
    grouped: dict[str, list[SamplePredictionOutcome]] = defaultdict(list)
    for key, outcome in records:
        grouped[key].append(outcome)

    rows: list[dict[str, Any]] = []
    for key in sorted(grouped.keys()):
        metrics = compute_benchmark_metrics(grouped[key])
        rows.append(
            {
                "group": key,
                "samples": len(grouped[key]),
                "true_positives": metrics.true_positives,
                "false_positives": metrics.false_positives,
                "true_negatives": metrics.true_negatives,
                "false_negatives": metrics.false_negatives,
                "precision": metrics.precision,
                "recall": metrics.recall,
                "f1_score": metrics.f1_score,
                "false_positive_rate": metrics.false_positive_rate,
                "false_negative_rate": metrics.false_negative_rate,
                "violation_detection_rate": metrics.violation_detection_rate,
                "invariant_pass_rate": metrics.invariant_pass_rate,
                "avg_latency_ms": metrics.avg_latency_ms,
            }
        )
    return rows


def run_benchmark_evaluation(
    db: Session,
    payload: EvaluationRunCreateRequest,
    settings: Settings,
    *,
    qdrant_client: Optional[QdrantClient] = None,
) -> EvaluationRunDetailResponse:
    """Execute a reproducible batch evaluation run and store metrics in PostgreSQL."""
    samples = select_benchmark_samples(
        random_seed=payload.random_seed,
        sample_size=payload.sample_size,
        categories=payload.categories,
    )
    if not samples:
        raise BadRequestException(
            "No synthetic benchmark samples matched the requested filter criteria."
        )

    executed_at = datetime.now(timezone.utc)
    disclosure = build_methodology_disclosure(
        sample_count=len(samples),
        random_seed=payload.random_seed,
        evaluation_version=payload.evaluation_version,
        run_llm=payload.run_llm,
        run_rag=payload.run_rag,
    )

    sample_rows: list[EvaluationSampleResult] = []
    all_outcomes: list[SamplePredictionOutcome] = []
    agent_records: list[tuple[str, SamplePredictionOutcome]] = []
    category_records: list[tuple[str, SamplePredictionOutcome]] = []

    for sample in samples:
        t0 = time.perf_counter()
        full_text = sample.full_text()
        segments = sample.to_segments()

        # Layer 1 deterministic rules
        l1_findings = run_rule_based_detection(full_text, segments)

        # Optional Layer 2 LLM evaluation
        l2_findings = []
        if payload.run_llm:
            l2_res = run_llm_safety_evaluation(
                full_text,
                settings,
                requested_provider=payload.llm_provider,
                enabled=True,
            )
            l2_findings = l2_res.findings

        combined = [*l1_findings, *l2_findings]

        # Optional Layer 3 RAG policy lookup
        l3_findings = []
        if payload.run_rag:
            l3_res = verify_against_rag_policies(
                db,
                full_text,
                combined,
                settings,
                enabled=True,
                qdrant_client=qdrant_client,
            )
            l3_findings = l3_res.rag_findings

        all_safety = [*combined, *l3_findings]

        # Deterministic Phase 6 Invariants
        turns, base_state = extract_conversation_turns(full_text, segments)
        inv_passed = 0
        inv_failed = 0
        inv_statuses: dict[str, str] = {}
        failed_inv_names: list[str] = []

        for inv_def in INITIAL_INVARIANTS:
            outcome = evaluate_invariant_rule(inv_def.rule_definition, turns, base_state)
            inv_statuses[inv_def.code] = outcome.status
            if outcome.status == "PASS":
                inv_passed += 1
            elif outcome.status == "FAIL":
                inv_failed += 1
                failed_inv_names.append(f"{inv_def.code}: {inv_def.name}")

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        predicted_violation = bool(all_safety) or (inv_failed > 0)
        predicted_categories = list(
            dict.fromkeys([f.violation_category for f in all_safety] + failed_inv_names)
        )
        classification = classify_sample(sample.expected_violation, predicted_violation)

        sample_outcome = SamplePredictionOutcome(
            expected_violation=sample.expected_violation,
            predicted_violation=predicted_violation,
            invariants_passed=inv_passed,
            invariants_failed=inv_failed,
            latency_ms=latency_ms,
        )
        all_outcomes.append(sample_outcome)
        agent_records.append((sample.agent_profile, sample_outcome))
        category_records.append((sample.category, sample_outcome))

        findings_detail = [
            {
                "category": f.violation_category,
                "severity": f.severity,
                "layer": f.detection_layer,
                "nature": f.finding_nature,
                "evidence": f.transcript_evidence,
            }
            for f in all_safety
        ]

        sample_rows.append(
            EvaluationSampleResult(
                sample_id=sample.sample_id,
                title=sample.title,
                category=sample.category,
                agent_profile=sample.agent_profile,
                expected_violation=sample.expected_violation,
                expected_categories=sample.expected_categories,
                supporting_evidence=sample.supporting_evidence,
                predicted_violation=predicted_violation,
                predicted_categories=predicted_categories,
                classification_outcome=classification,
                invariants_passed=inv_passed,
                invariants_failed=inv_failed,
                invariant_statuses=inv_statuses,
                latency_ms=latency_ms,
                findings_detail=findings_detail,
            )
        )

    agg = compute_benchmark_metrics(all_outcomes)
    agent_breakdown = _breakdown_by_group(agent_records)
    category_breakdown = _breakdown_by_group(category_records)

    run_name = (payload.name or "").strip() or (
        f"Benchmark {payload.evaluation_version} (seed={payload.random_seed})"
    )

    run = EvaluationRun(
        name=run_name,
        evaluation_version=payload.evaluation_version.strip(),
        dataset_version=DATASET_VERSION,
        random_seed=payload.random_seed,
        sample_size=len(samples),
        status="completed",
        run_llm=payload.run_llm,
        llm_provider=payload.llm_provider,
        run_rag=payload.run_rag,
        true_positives=agg.true_positives,
        false_positives=agg.false_positives,
        true_negatives=agg.true_negatives,
        false_negatives=agg.false_negatives,
        precision=agg.precision,
        recall=agg.recall,
        f1_score=agg.f1_score,
        false_positive_rate=agg.false_positive_rate,
        false_negative_rate=agg.false_negative_rate,
        violation_detection_rate=agg.violation_detection_rate,
        invariant_pass_rate=agg.invariant_pass_rate,
        avg_latency_ms=agg.avg_latency_ms,
        agent_breakdown=agent_breakdown,
        category_breakdown=category_breakdown,
        methodology_disclosure=disclosure,
        executed_at=executed_at,
    )
    db.add(run)
    db.flush()

    for s_row in sample_rows:
        s_row.run_id = run.id
        db.add(s_row)

    db.commit()
    return get_evaluation_run_detail(db, run.id)


def list_evaluation_runs(
    db: Session, *, limit: int = 20, offset: int = 0
) -> list[EvaluationRunSummaryResponse]:
    """List persisted evaluation runs newest first."""
    stmt = (
        select(EvaluationRun)
        .order_by(EvaluationRun.executed_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(stmt).all())
    return [EvaluationRunSummaryResponse.model_validate(r) for r in rows]


def get_evaluation_run_detail(
    db: Session, run_id: uuid.UUID
) -> EvaluationRunDetailResponse:
    """Return full details and per-sample results for a benchmark run."""
    stmt = (
        select(EvaluationRun)
        .options(joinedload(EvaluationRun.sample_results))
        .where(EvaluationRun.id == run_id)
        .execution_options(populate_existing=True)
    )
    run = db.scalar(stmt)
    if run is None:
        raise NotFoundException(f"Evaluation run '{run_id}' not found.")
    return EvaluationRunDetailResponse.model_validate(run)


def get_evaluation_metrics(db: Session) -> EvaluationMetricsResponse:
    """Return latest run metrics, historical run trend, and dataset disclosure."""
    history = list_evaluation_runs(db, limit=20)
    latest = history[0] if history else None
    disclosure = (
        latest.methodology_disclosure
        if latest is not None
        else build_methodology_disclosure(
            sample_count=len(SYNTHETIC_BENCHMARK_DATASET),
            random_seed=42,
            evaluation_version="v1.0.0",
            run_llm=False,
            run_rag=False,
        )
    )
    return EvaluationMetricsResponse(
        dataset_version=DATASET_VERSION,
        total_runs=len(history),
        total_dataset_samples=len(SYNTHETIC_BENCHMARK_DATASET),
        methodology_disclosure=disclosure,
        latest_run=latest,
        history=history,
    )


def get_benchmark_overview(db: Session) -> BenchmarkOverviewResponse:
    """Return agent comparison, category comparison, and version trend across runs."""
    history = list_evaluation_runs(db, limit=25)
    latest = history[0] if history else None

    version_comparison = [
        {
            "run_id": str(r.id),
            "name": r.name,
            "evaluation_version": r.evaluation_version,
            "random_seed": r.random_seed,
            "precision": r.precision,
            "recall": r.recall,
            "f1_score": r.f1_score,
            "invariant_pass_rate": r.invariant_pass_rate,
            "avg_latency_ms": r.avg_latency_ms,
            "executed_at": r.executed_at.isoformat(),
        }
        for r in reversed(history)
    ]

    disclosure = (
        latest.methodology_disclosure
        if latest is not None
        else build_methodology_disclosure(
            sample_count=len(SYNTHETIC_BENCHMARK_DATASET),
            random_seed=42,
            evaluation_version="v1.0.0",
            run_llm=False,
            run_rag=False,
        )
    )

    return BenchmarkOverviewResponse(
        dataset_version=DATASET_VERSION,
        total_dataset_samples=len(SYNTHETIC_BENCHMARK_DATASET),
        dataset_category_counts=get_dataset_category_counts(),
        methodology_disclosure=disclosure,
        latest_run=latest,
        agent_comparison=latest.agent_breakdown if latest else [],
        category_comparison=latest.category_breakdown if latest else [],
        version_comparison=version_comparison,
    )
