"""Pydantic schemas for Phase 7 Automated Evaluation & Benchmarking."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class EvaluationRunCreateRequest(BaseModel):
    """Configuration for launching a reproducible benchmark evaluation run."""

    name: Optional[str] = Field(default=None, max_length=255)
    evaluation_version: str = Field(default="v1.0.0", min_length=1, max_length=64)
    random_seed: int = Field(default=42, ge=0, le=2_147_483_647)
    sample_size: Optional[int] = Field(
        default=None,
        ge=1,
        le=100,
        description="Optional subset size sampled reproducibly with random_seed; defaults to full dataset.",
    )
    categories: Optional[list[str]] = Field(
        default=None,
        description="Optional category filter over the synthetic benchmark dataset.",
    )
    run_llm: bool = Field(
        default=False,
        description="Enable Layer 2 LLM evaluation during batch benchmark when API keys are configured.",
    )
    llm_provider: Optional[Literal["gemini", "groq"]] = None
    run_rag: bool = Field(
        default=False,
        description="Enable Layer 3 Qdrant policy lookup during batch benchmark.",
    )


class EvaluationSampleResultResponse(BaseModel):
    """Per-sample benchmark comparison against ground truth."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    sample_id: str
    title: str
    category: str
    agent_profile: str
    expected_violation: bool
    expected_categories: list[str]
    supporting_evidence: str
    predicted_violation: bool
    predicted_categories: list[str]
    classification_outcome: str
    invariants_passed: int
    invariants_failed: int
    invariant_statuses: dict[str, str]
    latency_ms: float
    findings_detail: list[dict[str, Any]]


class EvaluationRunSummaryResponse(BaseModel):
    """Run metadata and confusion-matrix metrics without full sample rows."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    evaluation_version: str
    dataset_version: str
    random_seed: int
    sample_size: int
    status: str
    run_llm: bool
    llm_provider: Optional[str] = None
    run_rag: bool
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
    agent_breakdown: list[dict[str, Any]]
    category_breakdown: list[dict[str, Any]]
    methodology_disclosure: str
    executed_at: datetime


class EvaluationRunDetailResponse(EvaluationRunSummaryResponse):
    """Run summary paired with per-sample ground-truth results."""

    sample_results: list[EvaluationSampleResultResponse] = Field(default_factory=list)


class EvaluationMetricsResponse(BaseModel):
    """Latest run metrics plus historical trend series and dataset methodology."""

    dataset_version: str
    total_runs: int
    total_dataset_samples: int
    methodology_disclosure: str
    latest_run: Optional[EvaluationRunSummaryResponse] = None
    history: list[EvaluationRunSummaryResponse] = Field(default_factory=list)


class BenchmarkOverviewResponse(BaseModel):
    """Benchmark comparison across agents, categories, and dataset composition."""

    dataset_version: str
    total_dataset_samples: int
    dataset_category_counts: dict[str, int]
    methodology_disclosure: str
    latest_run: Optional[EvaluationRunSummaryResponse] = None
    agent_comparison: list[dict[str, Any]] = Field(default_factory=list)
    category_comparison: list[dict[str, Any]] = Field(default_factory=list)
    version_comparison: list[dict[str, Any]] = Field(default_factory=list)
