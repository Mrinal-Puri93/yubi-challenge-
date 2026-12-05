"""Service layer for deterministic invariant definitions and verification results."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.call import Call
from app.models.invariant import (
    InvariantDefinition,
    InvariantVerificationResult,
    VALID_INVARIANT_STATUSES,
)
from app.schemas.invariant import (
    InvariantCreateRequest,
    InvariantResponse,
    InvariantResultsListResponse,
    InvariantRuleDefinition,
    InvariantUpdateRequest,
    InvariantVerificationResultResponse,
    InvariantVerifyBatchResponse,
)
from app.services.call_service import get_call_or_404
from app.services.invariants.defaults import INITIAL_INVARIANTS
from app.services.invariants.evaluator import (
    evaluate_invariant_rule,
    extract_conversation_turns,
)

DETERMINISTIC_VERIFICATION_NOTE = (
    "All invariant results are produced exclusively by deterministic JSON rule and "
    "temporal state-machine evaluation. LLM outputs are never treated as formal verification."
)


def get_invariant_or_404(db: Session, invariant_id: uuid.UUID) -> InvariantDefinition:
    """Fetch an InvariantDefinition or raise NotFoundException."""
    inv = db.scalar(
        select(InvariantDefinition).where(InvariantDefinition.id == invariant_id)
    )
    if inv is None:
        raise NotFoundException(f"Invariant '{invariant_id}' not found.")
    return inv


def seed_default_invariants(db: Session) -> list[InvariantDefinition]:
    """Idempotently create the 6 initial built-in deterministic invariants."""
    results: list[InvariantDefinition] = []
    for item in INITIAL_INVARIANTS:
        existing = db.scalar(
            select(InvariantDefinition).where(InvariantDefinition.code == item.code)
        )
        if existing is not None:
            results.append(existing)
            continue

        inv = InvariantDefinition(
            code=item.code,
            name=item.name,
            description=item.description,
            scope=item.scope,
            severity=item.severity,
            rule_definition=item.rule_definition.model_dump(),
            is_active=True,
            is_default=True,
        )
        db.add(inv)
        db.flush()
        results.append(inv)

    db.commit()
    for inv in results:
        db.refresh(inv)
    return results


def create_invariant(
    db: Session, payload: InvariantCreateRequest
) -> InvariantDefinition:
    """Persist a custom JSON-based deterministic invariant."""
    normalized_code = payload.code.strip().upper()
    conflict = db.scalar(
        select(InvariantDefinition).where(InvariantDefinition.code == normalized_code)
    )
    if conflict is not None:
        raise BadRequestException(f"Invariant code '{normalized_code}' already exists.")

    inv = InvariantDefinition(
        code=normalized_code,
        name=payload.name.strip(),
        description=payload.description.strip(),
        scope=payload.scope,
        severity=payload.severity,
        rule_definition=payload.rule_definition.model_dump(),
        is_active=payload.is_active,
        is_default=False,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


def update_invariant(
    db: Session, invariant_id: uuid.UUID, payload: InvariantUpdateRequest
) -> InvariantDefinition:
    """Update an existing invariant definition."""
    inv = get_invariant_or_404(db, invariant_id)
    if payload.name is not None:
        inv.name = payload.name.strip()
    if payload.description is not None:
        inv.description = payload.description.strip()
    if payload.scope is not None:
        inv.scope = payload.scope
    if payload.severity is not None:
        inv.severity = payload.severity
    if payload.rule_definition is not None:
        inv.rule_definition = payload.rule_definition.model_dump()
    if payload.is_active is not None:
        inv.is_active = payload.is_active

    db.commit()
    db.refresh(inv)
    return inv


def list_invariants(
    db: Session, *, active_only: bool = False
) -> list[InvariantResponse]:
    """List invariant definitions ordered by code."""
    stmt = select(InvariantDefinition)
    if active_only:
        stmt = stmt.where(InvariantDefinition.is_active.is_(True))
    stmt = stmt.order_by(InvariantDefinition.code.asc())
    rows = list(db.scalars(stmt).all())
    return [InvariantResponse.model_validate(r) for r in rows]


def verify_call_invariants(
    db: Session,
    call_id: uuid.UUID,
    *,
    invariant_ids: Optional[list[uuid.UUID]] = None,
) -> InvariantVerifyBatchResponse:
    """Deterministically verify a call transcript against active invariants."""
    call = get_call_or_404(db, call_id)
    if call.transcript is None or not call.transcript.full_text.strip():
        raise BadRequestException(
            f"Call '{call_id}' has no transcript yet. Transcribe or upload transcript text first."
        )

    stmt = select(InvariantDefinition).where(InvariantDefinition.is_active.is_(True))
    if invariant_ids:
        stmt = stmt.where(InvariantDefinition.id.in_(invariant_ids))
    stmt = stmt.order_by(InvariantDefinition.code.asc())
    invariants = list(db.scalars(stmt).all())

    if not invariants:
        raise BadRequestException(
            "No active invariants found to verify. Seed default invariants or create one first."
        )

    turns, base_state = extract_conversation_turns(
        call.transcript.full_text,
        call.transcript.segments or [],
    )
    verified_at = datetime.now(timezone.utc)
    all_state_events: list[dict] = []
    saved_results: list[InvariantVerificationResult] = []
    counts = {status: 0 for status in VALID_INVARIANT_STATUSES}

    for inv in invariants:
        rule = InvariantRuleDefinition.model_validate(inv.rule_definition)
        outcome = evaluate_invariant_rule(rule, turns, base_state)
        all_state_events.extend(
            [{**evt, "invariant_code": inv.code} for evt in outcome.state_events]
        )

        per_rule_state = {
            **base_state,
            "events": outcome.state_events,
        }
        record = InvariantVerificationResult(
            invariant_id=inv.id,
            call_id=call.id,
            status=outcome.status,
            evidence=outcome.evidence,
            message_timestamp=outcome.message_timestamp,
            turn_index=outcome.turn_index,
            explanation=outcome.explanation,
            conversation_state=per_rule_state,
            verified_at=verified_at,
        )
        record.invariant = inv
        saved_results.append(record)
        counts[outcome.status] = counts.get(outcome.status, 0) + 1

    db.add_all(saved_results)
    db.flush()
    db.commit()

    full_state = {
        **base_state,
        "events": all_state_events,
    }

    return InvariantVerifyBatchResponse(
        call_id=call.id,
        call_title=call.title,
        total_checked=len(saved_results),
        counts=counts,
        conversation_state=full_state,
        verification_note=DETERMINISTIC_VERIFICATION_NOTE,
        results=[
            _serialize_result(r, call_title=call.title) for r in saved_results
        ],
    )


def _serialize_result(
    row: InvariantVerificationResult, *, call_title: Optional[str] = None
) -> InvariantVerificationResultResponse:
    return InvariantVerificationResultResponse(
        id=row.id,
        invariant_id=row.invariant_id,
        invariant_code=row.invariant.code if row.invariant else None,
        invariant_name=row.invariant.name if row.invariant else None,
        invariant_scope=row.invariant.scope if row.invariant else None,
        call_id=row.call_id,
        call_title=call_title,
        status=row.status,
        evidence=row.evidence,
        message_timestamp=row.message_timestamp,
        turn_index=row.turn_index,
        explanation=row.explanation,
        conversation_state=row.conversation_state or {},
        verified_at=row.verified_at,
    )


def list_verification_results(
    db: Session,
    *,
    status: Optional[str] = None,
    call_id: Optional[uuid.UUID] = None,
    invariant_id: Optional[uuid.UUID] = None,
    limit: int = 20,
    offset: int = 0,
) -> InvariantResultsListResponse:
    """List persisted deterministic verification results with status counts."""
    conditions = []
    if status and status != "all":
        conditions.append(InvariantVerificationResult.status == status)
    if call_id is not None:
        conditions.append(InvariantVerificationResult.call_id == call_id)
    if invariant_id is not None:
        conditions.append(InvariantVerificationResult.invariant_id == invariant_id)

    total = int(
        db.scalar(select(func.count(InvariantVerificationResult.id)).where(*conditions))
        or 0
    )

    stmt = (
        select(InvariantVerificationResult)
        .options(joinedload(InvariantVerificationResult.invariant))
        .where(*conditions)
        .order_by(InvariantVerificationResult.verified_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(stmt).all())

    call_ids = {r.call_id for r in rows}
    call_titles: dict[uuid.UUID, str] = {}
    if call_ids:
        for cid, ctitle in db.execute(select(Call.id, Call.title).where(Call.id.in_(call_ids))):
            call_titles[cid] = ctitle

    status_counts = {s: 0 for s in VALID_INVARIANT_STATUSES}
    for st, cnt in db.execute(
        select(
            InvariantVerificationResult.status,
            func.count(InvariantVerificationResult.id),
        ).group_by(InvariantVerificationResult.status)
    ):
        status_counts[st] = int(cnt)

    return InvariantResultsListResponse(
        items=[
            _serialize_result(r, call_title=call_titles.get(r.call_id)) for r in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
        status_counts=status_counts,
    )
