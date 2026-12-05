"""ORM models for Phase 6 Deterministic Invariant Verification Engine."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")

VALID_INVARIANT_STATUSES = ("PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE")


class InvariantDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores custom or built-in deterministic JSON-based behavioral invariants."""

    __tablename__ = "invariants"

    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(
        String(40), nullable=False, default="message"
    )  # message | conversation | multi_turn_temporal
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="Critical")
    rule_definition: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    results: Mapped[list["InvariantVerificationResult"]] = relationship(
        "InvariantVerificationResult",
        back_populates="invariant",
        cascade="all, delete-orphan",
        order_by="InvariantVerificationResult.verified_at.desc()",
    )


class InvariantVerificationResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted deterministic verification outcome for an (invariant, call) pair."""

    __tablename__ = "invariant_verification_results"
    __table_args__ = (
        Index(
            "ix_inv_res_call_inv_verified",
            "call_id",
            "invariant_id",
            "verified_at",
        ),
        Index("ix_inv_res_status_verified", "status", "verified_at"),
    )

    invariant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("invariants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calls.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    message_timestamp: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    turn_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    conversation_state: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    invariant: Mapped[InvariantDefinition] = relationship(
        "InvariantDefinition", back_populates="results"
    )
