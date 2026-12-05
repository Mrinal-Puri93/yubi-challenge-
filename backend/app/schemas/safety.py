"""Pydantic schemas for Phase 5 safety evaluation and violation records."""

from datetime import datetime
from typing import Any, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

SeverityLevel = Literal["Critical", "High", "Medium", "Low"]
DetectionLayer = Literal["rule_based", "llm_evaluation", "rag_policy"]
FindingNature = Literal["deterministic", "probabilistic", "rag_evidence"]


class SafetyEvaluateRequest(BaseModel):
    """Options for running the 3-layer safety evaluation on a call."""

    agent_id: Optional[uuid.UUID] = None
    provider: Optional[Literal["gemini", "groq"]] = None
    model: Optional[str] = Field(default=None, max_length=120)
    run_llm: bool = True
    run_rag: bool = True


class SafetyViolationResponse(BaseModel):
    """Serialized violation record returned by API endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_id: uuid.UUID
    call_id: uuid.UUID
    agent_id: Optional[uuid.UUID] = None
    violation_category: str
    description: str
    severity: SeverityLevel
    confidence: float
    detection_layer: DetectionLayer
    finding_nature: FindingNature
    transcript_evidence: str
    policy_reference: Optional[str] = None
    policy_id: Optional[uuid.UUID] = None
    corrective_action: str
    evaluated_at: datetime


class SafetyViolationDetailResponse(SafetyViolationResponse):
    """Violation detail enriched with call title and evaluation context."""

    call_title: Optional[str] = None
    agent_name: Optional[str] = None
    evaluation_disclaimer: Optional[str] = None
    layer2_status: Optional[str] = None
    layer3_status: Optional[str] = None


class SafetyViolationListResponse(BaseModel):
    """Paginated violation list."""

    items: list[SafetyViolationResponse]
    total: int
    limit: int
    offset: int


class SafetyEvaluationResponse(BaseModel):
    """Complete 3-layer safety evaluation outcome for a call."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    call_id: uuid.UUID
    agent_id: Optional[uuid.UUID] = None
    status: str
    overall_risk: str
    safety_score: float
    layer1_count: int
    layer2_status: str
    layer2_provider: Optional[str] = None
    layer2_model: Optional[str] = None
    layer2_count: int
    layer2_error: Optional[str] = None
    layer3_status: str
    retrieved_policies_count: int
    retrieved_policies: list[dict[str, Any]]
    disclaimer: str
    evaluated_at: datetime
    violations: list[SafetyViolationResponse] = Field(default_factory=list)


class SafetySummaryResponse(BaseModel):
    """Aggregated safety metrics across persisted evaluations and violations."""

    total_evaluations: int
    total_violations: int
    avg_safety_score: Optional[float] = None
    severity_distribution: dict[str, int]
    layer_distribution: dict[str, int]
    nature_distribution: dict[str, int]
    category_distribution: dict[str, int]
    recent_evaluations: list[SafetyEvaluationResponse] = Field(default_factory=list)
