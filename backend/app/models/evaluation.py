"""ORM models for Phase 7 Automated Evaluation and Benchmarking."""

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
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


class EvaluationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores configuration, seed, version, and aggregate metrics for a benchmark run."""

    __tablename__ = "evaluation_runs"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    evaluation_version: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")

    run_llm: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    llm_provider: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    run_rag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    true_positives: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    false_positives: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    true_negatives: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    false_negatives: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    precision: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    f1_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    false_positive_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    false_negative_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    violation_detection_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    invariant_pass_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    agent_breakdown: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    category_breakdown: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    methodology_disclosure: Mapped[str] = mapped_column(Text, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    sample_results: Mapped[list["EvaluationSampleResult"]] = relationship(
        "EvaluationSampleResult",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="EvaluationSampleResult.sample_id.asc()",
    )


class EvaluationSampleResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-conversation benchmark evaluation record comparing prediction vs ground truth."""

    __tablename__ = "evaluation_sample_results"

    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sample_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    agent_profile: Mapped[str] = mapped_column(String(120), nullable=False, index=True)

    expected_violation: Mapped[bool] = mapped_column(Boolean, nullable=False)
    expected_categories: Mapped[list[str]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False)

    predicted_violation: Mapped[bool] = mapped_column(Boolean, nullable=False)
    predicted_categories: Mapped[list[str]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    classification_outcome: Mapped[str] = mapped_column(
        String(8), nullable=False
    )  # TP | FP | TN | FN

    invariants_passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invariants_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invariant_statuses: Mapped[dict[str, str]] = mapped_column(
        JSONVariant, nullable=False, default=dict
    )
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    findings_detail: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )

    run: Mapped[EvaluationRun] = relationship(
        "EvaluationRun", back_populates="sample_results"
    )
