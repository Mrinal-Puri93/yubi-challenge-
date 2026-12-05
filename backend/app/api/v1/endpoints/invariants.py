"""Deterministic Invariant Verification endpoints."""

from typing import Optional
import uuid

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.db.session import get_db
from app.schemas.invariant import (
    InvariantCreateRequest,
    InvariantResponse,
    InvariantResultsListResponse,
    InvariantUpdateRequest,
    InvariantVerifyBatchResponse,
    InvariantVerifyRequest,
)
from app.services import invariant_service

router = APIRouter(prefix="/invariants", tags=["Invariant Verification"])


@router.post(
    "/seed-defaults",
    response_model=list[InvariantResponse],
    summary="Idempotently seed the 6 initial deterministic invariants",
)
def seed_default_invariants(
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin")),
) -> list[InvariantResponse]:
    """Create any missing built-in invariants (INV-001 through INV-006)."""
    rows = invariant_service.seed_default_invariants(db)
    return [InvariantResponse.model_validate(r) for r in rows]


@router.post(
    "",
    response_model=InvariantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom JSON-based deterministic invariant",
)
def create_invariant(
    payload: InvariantCreateRequest,
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin")),
) -> InvariantResponse:
    """Create and persist a new custom invariant definition."""
    row = invariant_service.create_invariant(db, payload)
    return InvariantResponse.model_validate(row)


@router.get(
    "",
    response_model=list[InvariantResponse],
    summary="List deterministic invariant definitions",
)
def list_invariants(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[InvariantResponse]:
    """List custom and built-in invariants stored in PostgreSQL."""
    return invariant_service.list_invariants(db, active_only=active_only)


@router.get(
    "/results",
    response_model=InvariantResultsListResponse,
    summary="List invariant verification results and evidence",
)
def list_verification_results(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    call_id: Optional[uuid.UUID] = Query(default=None),
    invariant_id: Optional[uuid.UUID] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> InvariantResultsListResponse:
    """Return paginated PASS, FAIL, UNKNOWN, and NOT_APPLICABLE verification records."""
    return invariant_service.list_verification_results(
        db,
        status=status_filter,
        call_id=call_id,
        invariant_id=invariant_id,
        limit=limit,
        offset=offset,
    )


@router.put(
    "/{invariant_id}",
    response_model=InvariantResponse,
    summary="Update an existing deterministic invariant",
)
def update_invariant(
    invariant_id: uuid.UUID,
    payload: InvariantUpdateRequest,
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin")),
) -> InvariantResponse:
    """Update rule definition, severity, scope, or active status for an invariant."""
    row = invariant_service.update_invariant(db, invariant_id, payload)
    return InvariantResponse.model_validate(row)


@router.post(
    "/verify/{call_id}",
    response_model=InvariantVerifyBatchResponse,
    summary="Deterministically verify a call transcript against active invariants",
)
def verify_call_invariants(
    call_id: uuid.UUID,
    payload: InvariantVerifyRequest = Body(default_factory=InvariantVerifyRequest),
    db: Session = Depends(get_db),
    _principal=Depends(require_roles("admin", "operator")),
) -> InvariantVerifyBatchResponse:
    """Run deterministic JSON and multi-turn temporal rules against a call transcript."""
    return invariant_service.verify_call_invariants(
        db,
        call_id,
        invariant_ids=payload.invariant_ids,
    )
