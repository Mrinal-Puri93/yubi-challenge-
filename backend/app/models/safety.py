"""ORM models for Phase 5 AI Safety and Violation Detection Engine."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")

VALID_SEVERITIES = ("Critical", "High", "Medium", "Low")


class SafetyEvaluation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores metadata and layer status for a 3-layer safety evaluation run on a call."""

    __tablename__ = "safety_evaluations"
    __table_args__ = (
        Index("ix_safety_eval_call_evaluated_at", "call_id", "evaluated_at"),
        Index("ix_safety_eval_risk_evaluated_at", "overall_risk", "evaluated_at"),
    )

    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calls.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    overall_risk: Mapped[str] = mapped_column(String(24), nullable=False, default="Low")
    safety_score: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)

    layer1_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    layer2_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="skipped_unconfigured"
    )
    layer2_provider: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    layer2_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    layer2_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    layer2_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    layer3_status: Mapped[str] = mapped_column(
        String(48), nullable=False, default="no_relevant_policy_retrieved"
    )
    retrieved_policies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    retrieved_policies: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    violations: Mapped[list["SafetyViolation"]] = relationship(
        "SafetyViolation",
        back_populates="evaluation",
        cascade="all, delete-orphan",
        order_by="SafetyViolation.created_at.asc()",
    )


class SafetyViolation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores an individual safety violation detected by Layer 1, Layer 2, or Layer 3."""

    __tablename__ = "safety_violations"
    __table_args__ = (
        Index(
            "ix_safety_viol_sev_cat_eval",
            "severity",
            "violation_category",
            "evaluated_at",
        ),
        Index("ix_safety_viol_call_eval", "call_id", "evaluated_at"),
    )

    evaluation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("safety_evaluations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calls.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    violation_category: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    detection_layer: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    finding_nature: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    transcript_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    policy_reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)
    corrective_action: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    evaluation: Mapped[SafetyEvaluation] = relationship(
        "SafetyEvaluation", back_populates="violations"
    )
