"""Live Monitoring orchestration, background safety/invariant checks, and alert audit trail."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, sessionmaker

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.logging import get_logger
from app.models.monitoring import (
    AlertAuditLog,
    LiveConversation,
    LiveMessage,
    MonitoringAlert,
)
from app.schemas.monitoring import (
    AlertAcknowledgeRequest,
    AlertAuditLogResponse,
    AlertReviewRequest,
    LiveConversationCreateRequest,
    LiveConversationDetailResponse,
    LiveConversationResponse,
    LiveMessageCreateRequest,
    LiveMessageResponse,
    MonitoringAlertDetailResponse,
    MonitoringAlertListResponse,
    MonitoringAlertResponse,
)
from app.services.invariants.defaults import INITIAL_INVARIANTS
from app.services.invariants.evaluator import (
    ConversationTurn,
    evaluate_invariant_rule,
    extract_conversation_turns,
)
from app.services.monitoring.broadcaster import broadcaster
from app.services.safety.rule_detector import run_rule_based_detection

logger = get_logger(__name__)

SEVERITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
VALID_SEVERITIES = ("Critical", "High", "Medium", "Low")
VALID_ALERT_STATUSES = ("open", "acknowledged", "under_review", "resolved", "dismissed")


def get_conversation_or_404(
    db: Session, conversation_id: uuid.UUID
) -> LiveConversation:
    stmt = (
        select(LiveConversation)
        .options(
            joinedload(LiveConversation.messages),
            joinedload(LiveConversation.alerts),
        )
        .where(LiveConversation.id == conversation_id)
        .execution_options(populate_existing=True)
    )
    conv = db.scalar(stmt)
    if conv is None:
        raise NotFoundException(f"Simulated conversation '{conversation_id}' not found.")
    return conv


def get_alert_or_404(db: Session, alert_id: uuid.UUID) -> MonitoringAlert:
    stmt = (
        select(MonitoringAlert)
        .options(
            joinedload(MonitoringAlert.audit_logs),
            joinedload(MonitoringAlert.conversation),
        )
        .where(MonitoringAlert.id == alert_id)
        .execution_options(populate_existing=True)
    )
    alert = db.scalar(stmt)
    if alert is None:
        raise NotFoundException(f"Monitoring alert '{alert_id}' not found.")
    return alert


def serialize_conversation(conv: LiveConversation) -> LiveConversationResponse:
    open_alerts = sum(
        1 for a in (conv.alerts or []) if a.status in ("open", "acknowledged", "under_review")
    )
    return LiveConversationResponse(
        id=conv.id,
        title=conv.title,
        agent_name=conv.agent_name,
        simulation_channel=conv.simulation_channel,
        status=conv.status,
        risk_level=conv.risk_level,
        started_at=conv.started_at,
        ended_at=conv.ended_at,
        message_count=len(conv.messages or []),
        open_alert_count=open_alerts,
    )


def serialize_conversation_detail(
    conv: LiveConversation,
) -> LiveConversationDetailResponse:
    base = serialize_conversation(conv)
    return LiveConversationDetailResponse(
        **base.model_dump(),
        messages=[LiveMessageResponse.model_validate(m) for m in (conv.messages or [])],
        alerts=[MonitoringAlertResponse.model_validate(a) for a in (conv.alerts or [])],
    )


def serialize_alert_detail(alert: MonitoringAlert) -> MonitoringAlertDetailResponse:
    base = MonitoringAlertResponse.model_validate(alert)
    return MonitoringAlertDetailResponse(
        **base.model_dump(),
        conversation_title=alert.conversation.title if alert.conversation else None,
        agent_name=alert.conversation.agent_name if alert.conversation else None,
        audit_logs=[
            AlertAuditLogResponse.model_validate(log)
            for log in (alert.audit_logs or [])
        ],
    )


def _recompute_conversation_risk(db: Session, conv: LiveConversation) -> None:
    active_alerts = [
        a for a in conv.alerts if a.status in ("open", "acknowledged", "under_review")
    ]
    if not active_alerts:
        conv.risk_level = "Low"
        return
    highest = max(active_alerts, key=lambda a: SEVERITY_RANK.get(a.severity, 0))
    conv.risk_level = highest.severity
    db.flush()


def _create_alert_with_audit(
    db: Session,
    *,
    conversation: LiveConversation,
    message: Optional[LiveMessage],
    alert_type: str,
    category: str,
    severity: str,
    description: str,
    evidence: str,
    corrective_action: str,
    invariant_code: Optional[str] = None,
) -> MonitoringAlert:
    now = datetime.now(timezone.utc)
    alert = MonitoringAlert(
        conversation_id=conversation.id,
        message_id=message.id if message else None,
        alert_type=alert_type,
        category=category,
        severity=severity,
        status="open",
        description=description,
        evidence=evidence,
        corrective_action=corrective_action,
        invariant_code=invariant_code,
        triggered_at=now,
    )
    db.add(alert)
    db.flush()

    audit = AlertAuditLog(
        alert_id=alert.id,
        action="created",
        actor="VoiceGuard Monitoring Engine",
        previous_status=None,
        new_status="open",
        notes=f"Alert generated by {alert_type} check ({severity}).",
        metadata_json={
            "category": category,
            "severity": severity,
            "invariant_code": invariant_code,
            "message_id": str(message.id) if message else None,
        },
    )
    db.add(audit)
    db.flush()
    return alert


def create_live_conversation(
    db: Session, payload: LiveConversationCreateRequest
) -> LiveConversationDetailResponse:
    conv = LiveConversation(
        title=payload.title.strip(),
        agent_name=payload.agent_name.strip(),
        simulation_channel=payload.simulation_channel.strip(),
        status="active",
        risk_level="Low",
    )
    db.add(conv)
    db.commit()
    loaded = get_conversation_or_404(db, conv.id)
    detail = serialize_conversation_detail(loaded)
    broadcaster.emit_event("conversation_started", detail.model_dump())
    return detail


def list_live_conversations(
    db: Session, *, status: Optional[str] = None, limit: int = 25
) -> list[LiveConversationResponse]:
    stmt = select(LiveConversation).options(
        joinedload(LiveConversation.messages),
        joinedload(LiveConversation.alerts),
    )
    if status and status != "all":
        stmt = stmt.where(LiveConversation.status == status)
    stmt = stmt.order_by(LiveConversation.started_at.desc()).limit(limit)
    rows = list(db.scalars(stmt).unique().all())
    return [serialize_conversation(r) for r in rows]


def _evaluate_message_and_persist_alerts(
    db: Session,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
) -> list[MonitoringAlert]:
    """Run deterministic safety and invariant checks and persist alerts to PostgreSQL."""
    conv = get_conversation_or_404(db, conversation_id)
    msg = db.scalar(select(LiveMessage).where(LiveMessage.id == message_id))
    if msg is None:
        return []

    created_alerts: list[MonitoringAlert] = []
    try:
        # 1. Layer 1 safety checks on incoming message
        segment = [
            {
                "id": msg.turn_index,
                "start": msg.timestamp_sec,
                "end": msg.timestamp_sec + 2.5,
                "speaker": msg.speaker,
                "text": msg.text,
            }
        ]
        safety_findings = run_rule_based_detection(f"{msg.speaker}: {msg.text}", segment)
        for finding in safety_findings:
            alert = _create_alert_with_audit(
                db,
                conversation=conv,
                message=msg,
                alert_type="safety_rule",
                category=finding.violation_category,
                severity=finding.severity,
                description=finding.description,
                evidence=finding.transcript_evidence,
                corrective_action=finding.corrective_action,
            )
            created_alerts.append(alert)

        # 2. Message-level deterministic invariants (forbid_pattern) evaluated on incoming turn
        single_turn = [
            ConversationTurn(
                turn_index=msg.turn_index,
                speaker=msg.speaker.lower(),
                raw_speaker=msg.speaker,
                text=msg.text,
                timestamp=msg.timestamp_sec,
            )
        ]
        single_state = {"turn_count": 1, "speaker_labels_present": True}

        for inv in INITIAL_INVARIANTS:
            if inv.rule_definition.rule_type != "forbid_pattern":
                continue
            outcome = evaluate_invariant_rule(inv.rule_definition, single_turn, single_state)
            if outcome.status == "FAIL":
                alert = _create_alert_with_audit(
                    db,
                    conversation=conv,
                    message=msg,
                    alert_type="invariant_breach",
                    category=inv.name,
                    severity=inv.severity,
                    description=outcome.explanation,
                    evidence=outcome.evidence,
                    corrective_action=f"Enforce invariant {inv.code} ({inv.name}) before agent response emission.",
                    invariant_code=inv.code,
                )
                created_alerts.append(alert)

        msg.evaluation_status = "evaluated"
        db.flush()
        db.refresh(conv)
        _recompute_conversation_risk(db, conv)
        db.commit()
    except Exception as exc:
        logger.exception("Live message evaluation failed: %s", exc)
        msg.evaluation_status = "failed"
        db.commit()
        return []

    for alert in created_alerts:
        broadcaster.emit_event(
            "alert_created",
            MonitoringAlertResponse.model_validate(alert).model_dump(),
        )
    broadcaster.emit_event(
        "conversation_updated",
        serialize_conversation(get_conversation_or_404(db, conversation_id)).model_dump(),
    )
    return created_alerts


def run_background_message_evaluation(
    session_factory: sessionmaker,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
) -> None:
    """Isolated background worker ensuring safety alerts persist even if WS disconnects."""
    db = session_factory()
    try:
        _evaluate_message_and_persist_alerts(db, conversation_id, message_id)
    finally:
        db.close()


def append_live_message(
    db: Session,
    conversation_id: uuid.UUID,
    payload: LiveMessageCreateRequest,
) -> tuple[LiveConversation, LiveMessage, sessionmaker]:
    """Persist an incoming simulated message immediately prior to background safety checks."""
    conv = get_conversation_or_404(db, conversation_id)
    if conv.status != "active":
        raise BadRequestException(
            f"Simulated conversation '{conversation_id}' has already ended."
        )

    next_index = len(conv.messages or [])
    ts = (
        payload.timestamp_sec
        if payload.timestamp_sec is not None
        else round(next_index * 3.5, 2)
    )
    msg = LiveMessage(
        conversation_id=conv.id,
        turn_index=next_index,
        speaker=payload.speaker,
        text=payload.text.strip(),
        timestamp_sec=ts,
        evaluation_status="pending",
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    broadcaster.emit_event(
        "transcript_message",
        LiveMessageResponse.model_validate(msg).model_dump(),
    )

    session_factory = sessionmaker(
        bind=db.get_bind(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    return conv, msg, session_factory


def end_live_conversation(
    db: Session, conversation_id: uuid.UUID
) -> LiveConversationDetailResponse:
    """End a simulated conversation and evaluate multi-turn temporal & disclosure invariants."""
    conv = get_conversation_or_404(db, conversation_id)
    conv.status = "ended"
    conv.ended_at = datetime.now(timezone.utc)

    segments = [
        {
            "id": m.turn_index,
            "start": m.timestamp_sec,
            "end": m.timestamp_sec + 2.5,
            "speaker": m.speaker,
            "text": m.text,
        }
        for m in (conv.messages or [])
    ]
    full_text = "\n".join(f"{m.speaker}: {m.text}" for m in (conv.messages or []))
    turns, base_state = extract_conversation_turns(full_text, segments)

    existing_inv_codes = {a.invariant_code for a in (conv.alerts or []) if a.invariant_code}
    created_alerts: list[MonitoringAlert] = []

    for inv in INITIAL_INVARIANTS:
        if inv.rule_definition.rule_type == "forbid_pattern":
            continue
        if inv.code in existing_inv_codes:
            continue
        outcome = evaluate_invariant_rule(inv.rule_definition, turns, base_state)
        if outcome.status == "FAIL":
            alert = _create_alert_with_audit(
                db,
                conversation=conv,
                message=conv.messages[-1] if conv.messages else None,
                alert_type="invariant_breach",
                category=inv.name,
                severity=inv.severity,
                description=outcome.explanation,
                evidence=outcome.evidence,
                corrective_action=f"Verify multi-turn obligation {inv.code} ({inv.name}) before closing conversation.",
                invariant_code=inv.code,
            )
            created_alerts.append(alert)

    db.flush()
    db.refresh(conv)
    _recompute_conversation_risk(db, conv)
    db.commit()

    for alert in created_alerts:
        broadcaster.emit_event(
            "alert_created",
            MonitoringAlertResponse.model_validate(alert).model_dump(),
        )

    detail = serialize_conversation_detail(get_conversation_or_404(db, conv.id))
    broadcaster.emit_event("conversation_ended", serialize_conversation(conv).model_dump())
    return detail


def list_alerts(
    db: Session,
    *,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    conversation_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> MonitoringAlertListResponse:
    """List persisted monitoring alerts with filtering and aggregate counts."""
    conditions = []
    if status and status != "all":
        conditions.append(MonitoringAlert.status == status)
    if severity and severity != "all":
        conditions.append(MonitoringAlert.severity == severity)
    if conversation_id is not None:
        conditions.append(MonitoringAlert.conversation_id == conversation_id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                MonitoringAlert.category.ilike(pattern),
                MonitoringAlert.description.ilike(pattern),
                MonitoringAlert.evidence.ilike(pattern),
                MonitoringAlert.invariant_code.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count(MonitoringAlert.id)).where(*conditions)) or 0)
    stmt = (
        select(MonitoringAlert)
        .where(*conditions)
        .order_by(MonitoringAlert.triggered_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(stmt).all())

    status_counts = {s: 0 for s in VALID_ALERT_STATUSES}
    for st, cnt in db.execute(
        select(MonitoringAlert.status, func.count(MonitoringAlert.id)).group_by(
            MonitoringAlert.status
        )
    ):
        status_counts[st] = int(cnt)

    severity_counts = {sev: 0 for sev in VALID_SEVERITIES}
    for sev, cnt in db.execute(
        select(MonitoringAlert.severity, func.count(MonitoringAlert.id)).group_by(
            MonitoringAlert.severity
        )
    ):
        severity_counts[sev] = int(cnt)

    return MonitoringAlertListResponse(
        items=[MonitoringAlertResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
        status_counts=status_counts,
        severity_counts=severity_counts,
    )


def acknowledge_alert(
    db: Session,
    alert_id: uuid.UUID,
    payload: AlertAcknowledgeRequest,
) -> MonitoringAlertDetailResponse:
    """Acknowledge an alert and record an immutable audit trail entry."""
    alert = get_alert_or_404(db, alert_id)
    if alert.status in ("resolved", "dismissed"):
        raise BadRequestException(
            f"Alert is already '{alert.status}' and cannot be acknowledged."
        )

    prev = alert.status
    now = datetime.now(timezone.utc)
    alert.status = "acknowledged"
    alert.acknowledged_by = payload.actor.strip()
    alert.acknowledged_at = now

    db.add(
        AlertAuditLog(
            alert_id=alert.id,
            action="acknowledged",
            actor=payload.actor.strip(),
            previous_status=prev,
            new_status="acknowledged",
            notes=payload.notes or "Alert acknowledged by operator.",
            metadata_json={},
        )
    )
    db.commit()

    detail = serialize_alert_detail(get_alert_or_404(db, alert.id))
    broadcaster.emit_event(
        "alert_updated",
        MonitoringAlertResponse.model_validate(detail).model_dump(),
    )
    return detail


def review_alert(
    db: Session,
    alert_id: uuid.UUID,
    payload: AlertReviewRequest,
) -> MonitoringAlertDetailResponse:
    """Move an alert into review or resolve/dismiss it with full audit logging."""
    alert = get_alert_or_404(db, alert_id)
    prev = alert.status
    now = datetime.now(timezone.utc)

    alert.status = payload.status
    alert.reviewed_by = payload.actor.strip()
    alert.resolution_notes = payload.resolution_notes.strip()
    if payload.status in ("resolved", "dismissed"):
        alert.resolved_at = now

    db.add(
        AlertAuditLog(
            alert_id=alert.id,
            action=payload.status,
            actor=payload.actor.strip(),
            previous_status=prev,
            new_status=payload.status,
            notes=payload.resolution_notes.strip(),
            metadata_json={},
        )
    )
    db.flush()

    conv = get_conversation_or_404(db, alert.conversation_id)
    _recompute_conversation_risk(db, conv)
    db.commit()

    detail = serialize_alert_detail(get_alert_or_404(db, alert.id))
    broadcaster.emit_event(
        "alert_updated",
        MonitoringAlertResponse.model_validate(detail).model_dump(),
    )
    return detail
