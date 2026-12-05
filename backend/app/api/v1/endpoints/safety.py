"""3-Layer AI Safety Evaluation and Violation Endpoints."""

from typing import Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_roles
from app.db.session import get_db
from app.schemas.safety import (
    SafetyEvaluateRequest,
    SafetyEvaluationResponse,
    SafetySummaryResponse,
    SafetyViolationDetailResponse,
    SafetyViolationListResponse,
)
from app.services import safety_service

router = APIRouter(prefix="/safety", tags=["Safety Evaluation & Violations"])


@router.post(
    "/evaluate/{call_id}",
    response_model=SafetyEvaluationResponse,
    summary="Run 3-layer safety evaluation on a call transcript",
)
def evaluate_call(
    call_id: uuid.UUID,
    payload: SafetyEvaluateRequest = Body(default_factory=SafetyEvaluateRequest),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> SafetyEvaluationResponse:
    """Evaluate a call using deterministic rules (L1), LLM review (L2), and RAG policies (L3)."""
    return safety_service.evaluate_call_safety(db, call_id, payload, settings)


@router.get(
    "/violations",
    response_model=SafetyViolationListResponse,
    summary="List detected safety violations with filtering and pagination",
)
def list_violations(
    severity: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    detection_layer: Optional[str] = Query(default=None),
    finding_nature: Optional[str] = Query(default=None),
    call_id: Optional[uuid.UUID] = Query(default=None),
    agent_id: Optional[uuid.UUID] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> SafetyViolationListResponse:
    """Return paginated violation records stored in PostgreSQL."""
    return safety_service.list_violations(
        db,
        severity=severity,
        category=category,
        detection_layer=detection_layer,
        finding_nature=finding_nature,
        call_id=call_id,
        agent_id=agent_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/violations/{violation_id}",
    response_model=SafetyViolationDetailResponse,
    summary="Get detailed violation record with transcript evidence and policy reference",
)
def get_violation_detail(
    violation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SafetyViolationDetailResponse:
    """Fetch full violation metadata, evidence, policy reference, and corrective action."""
    return safety_service.get_violation_detail(db, violation_id)


@router.get(
    "/summary",
    response_model=SafetySummaryResponse,
    summary="Get aggregated safety evaluation summary and severity distribution",
)
def get_safety_summary(
    db: Session = Depends(get_db),
) -> SafetySummaryResponse:
    """Return database-backed counts across severities, layers, and recent evaluations."""
    return safety_service.get_safety_summary(db)
