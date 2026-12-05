"""ORM models for Phase 8 Live Monitoring, Alerts, and Audit Trail."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class LiveConversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a simulated active or ended voice conversation being monitored live."""

    __tablename__ = "live_conversations"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(120), nullable=False)
    simulation_channel: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Simulated Conversation Stream"
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="active", index=True
    )  # active | ended
    risk_level: Mapped[str] = mapped_column(String(24), nullable=False, default="Low")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    messages: Mapped[list["LiveMessage"]] = relationship(
        "LiveMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="LiveMessage.turn_index.asc()",
    )
    alerts: Mapped[list["MonitoringAlert"]] = relationship(
        "MonitoringAlert",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="MonitoringAlert.triggered_at.desc()",
    )


class LiveMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual streamed message turn in a simulated live conversation."""

    __tablename__ = "live_messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("live_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_sec: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evaluation_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending"
    )  # pending | evaluated | failed

    conversation: Mapped[LiveConversation] = relationship(
        "LiveConversation", back_populates="messages"
    )


class MonitoringAlert(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted safety/invariant alert generated during live conversation monitoring."""

    __tablename__ = "monitoring_alerts"
    __table_args__ = (
        Index(
            "ix_mon_alerts_status_sev_triggered",
            "status",
            "severity",
            "triggered_at",
        ),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("live_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("live_messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    alert_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="safety_rule"
    )  # safety_rule | invariant_breach
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="open", index=True
    )  # open | acknowledged | under_review | resolved | dismissed
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    corrective_action: Mapped[str] = mapped_column(Text, nullable=False)
    invariant_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    conversation: Mapped[LiveConversation] = relationship(
        "LiveConversation", back_populates="alerts"
    )
    audit_logs: Mapped[list["AlertAuditLog"]] = relationship(
        "AlertAuditLog",
        back_populates="alert",
        cascade="all, delete-orphan",
        order_by="AlertAuditLog.created_at.asc()",
    )


class AlertAuditLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable audit trail recording every alert lifecycle action."""

    __tablename__ = "alert_audit_logs"

    alert_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monitoring_alerts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # created | acknowledged | under_review | resolved | dismissed
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    previous_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )

    alert: Mapped[MonitoringAlert] = relationship(
        "MonitoringAlert", back_populates="audit_logs"
    )
