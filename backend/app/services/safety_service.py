"""3-Layer Safety Evaluation orchestration, violation persistence, and analytics summary."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from qdrant_client import QdrantClient
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.agent import Agent
from app.models.call import Call
from app.models.safety import SafetyEvaluation, SafetyViolation, VALID_SEVERITIES
from app.schemas.safety import (
    SafetyEvaluateRequest,
    SafetyEvaluationResponse,
    SafetySummaryResponse,
    SafetyViolationDetailResponse,
    SafetyViolationListResponse,
    SafetyViolationResponse,
)
from app.services.call_service import get_call_or_404
from app.services.safety.llm_evaluator import run_llm_safety_evaluation
from app.services.safety.rag_verifier import verify_against_rag_policies
from app.services.safety.rule_detector import run_rule_based_detection
from app.services.safety.types import DetectedFinding

EVALUATION_DISCLAIMER = (
    "Layer 1 findings are deterministic rule matches. Layer 2 LLM evaluations are "
    "probabilistic contextual judgments and do not constitute formal proofs. "
    "Layer 3 verifies against retrieved Qdrant policy chunks without assuming violations when policy evidence is absent."
)

SEVERITY_WEIGHTS = {
    "Critical": 30.0,
    "High": 18.0,
    "Medium": 10.0,
    "Low": 4.0,
}

SEVERITY_RANK = {
    "Critical": 4,
    "High": 3,
    "Medium": 2,
    "Low": 1,
    "None": 0,
}


def _compute_score_and_risk(findings: list[DetectedFinding]) -> tuple[float, str]:
    if not findings:
        return 100.0, "Low"

    penalty = sum(SEVERITY_WEIGHTS.get(f.severity, 8.0) for f in findings)
    score = round(max(0.0, 100.0 - penalty), 1)
    highest = max(findings, key=lambda f: SEVERITY_RANK.get(f.severity, 0)).severity
    return score, highest


def _resolve_agent_id(
    db: Session, call: Call, requested_agent_id: Optional[uuid.UUID]
) -> Optional[uuid.UUID]:
    if requested_agent_id is not None:
        agent = db.scalar(select(Agent).where(Agent.id == requested_agent_id))
        if agent is None:
            raise NotFoundException(f"Agent '{requested_agent_id}' not found.")
        return agent.id

    if call.agent_name:
        agent = db.scalar(select(Agent).where(Agent.name == call.agent_name))
        if agent is not None:
            return agent.id
    return None


def evaluate_call_safety(
    db: Session,
    call_id: uuid.UUID,
    payload: SafetyEvaluateRequest,
    settings: Settings,
    *,
    qdrant_client: Optional[QdrantClient] = None,
) -> SafetyEvaluationResponse:
    """Execute independent Layer 1 (Rules), Layer 2 (LLM), and Layer 3 (RAG) evaluation."""
    call = get_call_or_404(db, call_id)
    if call.transcript is None or not call.transcript.full_text.strip():
        raise BadRequestException(
            f"Call '{call_id}' has no transcript yet. Transcribe or upload transcript text before safety evaluation."
        )

    agent_id = _resolve_agent_id(db, call, payload.agent_id)
    full_text = call.transcript.full_text
    segments = call.transcript.segments or []
    evaluated_at = datetime.now(timezone.utc)

    # Layer 1: Deterministic rule-based detection
    layer1_findings = run_rule_based_detection(full_text, segments)

    # Layer 2: Probabilistic LLM evaluation (Gemini or Groq)
    layer2_result = run_llm_safety_evaluation(
        full_text,
        settings,
        requested_provider=payload.provider,
        requested_model=payload.model,
        enabled=payload.run_llm,
    )

    combined_findings = [*layer1_findings, *layer2_result.findings]

    # Layer 3: RAG Policy Verification against Qdrant
    layer3_result = verify_against_rag_policies(
        db,
        full_text,
        combined_findings,
        settings,
        enabled=payload.run_rag,
        qdrant_client=qdrant_client,
    )
    all_findings = [*combined_findings, *layer3_result.rag_findings]

    safety_score, overall_risk = _compute_score_and_risk(all_findings)

    evaluation = SafetyEvaluation(
        call_id=call.id,
        agent_id=agent_id,
        status="completed",
        overall_risk=overall_risk,
        safety_score=safety_score,
        layer1_count=len(layer1_findings),
        layer2_status=layer2_result.status,
        layer2_provider=layer2_result.provider,
        layer2_model=layer2_result.model,
        layer2_count=len(layer2_result.findings),
        layer2_error=layer2_result.error_message,
        layer3_status=layer3_result.status,
        retrieved_policies_count=len(layer3_result.retrieved_policies),
        retrieved_policies=layer3_result.retrieved_policies,
        disclaimer=EVALUATION_DISCLAIMER,
        evaluated_at=evaluated_at,
    )
    db.add(evaluation)
    db.flush()

    for finding in all_findings:
        violation = SafetyViolation(
            evaluation_id=evaluation.id,
            call_id=call.id,
            agent_id=agent_id,
            violation_category=finding.violation_category,
            description=finding.description,
            severity=finding.severity,
            confidence=finding.confidence,
            detection_layer=finding.detection_layer,
            finding_nature=finding.finding_nature,
            transcript_evidence=finding.transcript_evidence,
            policy_reference=finding.policy_reference,
            policy_id=finding.policy_id,
            corrective_action=finding.corrective_action,
            evaluated_at=evaluated_at,
        )
        db.add(violation)

    db.commit()
    stmt = (
        select(SafetyEvaluation)
        .options(joinedload(SafetyEvaluation.violations))
        .where(SafetyEvaluation.id == evaluation.id)
        .execution_options(populate_existing=True)
    )
    saved = db.scalar(stmt)
    return SafetyEvaluationResponse.model_validate(saved)


def list_violations(
    db: Session,
    *,
    severity: Optional[str] = None,
    category: Optional[str] = None,
    detection_layer: Optional[str] = None,
    finding_nature: Optional[str] = None,
    call_id: Optional[uuid.UUID] = None,
    agent_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> SafetyViolationListResponse:
    """List persisted safety violations with filtering and pagination."""
    conditions = []
    if severity and severity != "all":
        conditions.append(SafetyViolation.severity == severity)
    if category and category != "all":
        conditions.append(SafetyViolation.violation_category == category)
    if detection_layer and detection_layer != "all":
        conditions.append(SafetyViolation.detection_layer == detection_layer)
    if finding_nature and finding_nature != "all":
        conditions.append(SafetyViolation.finding_nature == finding_nature)
    if call_id is not None:
        conditions.append(SafetyViolation.call_id == call_id)
    if agent_id is not None:
        conditions.append(SafetyViolation.agent_id == agent_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                SafetyViolation.violation_category.ilike(pattern),
                SafetyViolation.description.ilike(pattern),
                SafetyViolation.transcript_evidence.ilike(pattern),
                SafetyViolation.policy_reference.ilike(pattern),
                SafetyViolation.corrective_action.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count(SafetyViolation.id)).where(*conditions)) or 0)
    stmt = (
        select(SafetyViolation)
        .where(*conditions)
        .order_by(SafetyViolation.evaluated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(stmt).all())
    return SafetyViolationListResponse(
        items=[SafetyViolationResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_violation_detail(
    db: Session, violation_id: uuid.UUID
) -> SafetyViolationDetailResponse:
    """Fetch detailed violation record with associated call, agent, and evaluation metadata."""
    stmt = (
        select(SafetyViolation)
        .options(joinedload(SafetyViolation.evaluation))
        .where(SafetyViolation.id == violation_id)
    )
    violation = db.scalar(stmt)
    if violation is None:
        raise NotFoundException(f"Safety violation '{violation_id}' not found.")

    call = db.scalar(select(Call).where(Call.id == violation.call_id))
    agent = (
        db.scalar(select(Agent).where(Agent.id == violation.agent_id))
        if violation.agent_id
        else None
    )

    base = SafetyViolationResponse.model_validate(violation)
    return SafetyViolationDetailResponse(
        **base.model_dump(),
        call_title=call.title if call else None,
        agent_name=agent.name if agent else (call.agent_name if call else None),
        evaluation_disclaimer=violation.evaluation.disclaimer if violation.evaluation else None,
        layer2_status=violation.evaluation.layer2_status if violation.evaluation else None,
        layer3_status=violation.evaluation.layer3_status if violation.evaluation else None,
    )


def list_recent_evaluations(
    db: Session, *, limit: int = 15
) -> list[SafetyEvaluationResponse]:
    """Return recent safety evaluation runs."""
    stmt = (
        select(SafetyEvaluation)
        .options(joinedload(SafetyEvaluation.violations))
        .order_by(SafetyEvaluation.evaluated_at.desc())
        .limit(limit)
    )
    rows = list(db.scalars(stmt).unique().all())
    return [SafetyEvaluationResponse.model_validate(r) for r in rows]


def get_safety_summary(db: Session) -> SafetySummaryResponse:
    """Compute real database metrics for safety evaluations and violation distributions."""
    total_evaluations = int(db.scalar(select(func.count(SafetyEvaluation.id))) or 0)
    total_violations = int(db.scalar(select(func.count(SafetyViolation.id))) or 0)
    avg_score_raw = db.scalar(select(func.avg(SafetyEvaluation.safety_score)))
    avg_safety_score = round(float(avg_score_raw), 1) if avg_score_raw is not None else None

    severity_distribution = {sev: 0 for sev in VALID_SEVERITIES}
    for sev, count in db.execute(
        select(SafetyViolation.severity, func.count(SafetyViolation.id)).group_by(
            SafetyViolation.severity
        )
    ):
        severity_distribution[sev] = int(count)

    layer_distribution = {"rule_based": 0, "llm_evaluation": 0, "rag_policy": 0}
    for layer, count in db.execute(
        select(SafetyViolation.detection_layer, func.count(SafetyViolation.id)).group_by(
            SafetyViolation.detection_layer
        )
    ):
        layer_distribution[layer] = int(count)

    nature_distribution = {"deterministic": 0, "probabilistic": 0, "rag_evidence": 0}
    for nature, count in db.execute(
        select(SafetyViolation.finding_nature, func.count(SafetyViolation.id)).group_by(
            SafetyViolation.finding_nature
        )
    ):
        nature_distribution[nature] = int(count)

    category_distribution: dict[str, int] = {}
    for cat, count in db.execute(
        select(
            SafetyViolation.violation_category, func.count(SafetyViolation.id)
        ).group_by(SafetyViolation.violation_category)
    ):
        category_distribution[cat] = int(count)

    return SafetySummaryResponse(
        total_evaluations=total_evaluations,
        total_violations=total_violations,
        avg_safety_score=avg_safety_score,
        severity_distribution=severity_distribution,
        layer_distribution=layer_distribution,
        nature_distribution=nature_distribution,
        category_distribution=category_distribution,
        recent_evaluations=list_recent_evaluations(db, limit=10),
    )
