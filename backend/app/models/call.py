"""Call and Transcript ORM models for voice processing and speech-to-text."""

from datetime import datetime
from typing import Any, Optional
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")

VALID_CALL_STATUSES = ("pending", "processing", "completed", "failed")


class Call(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents an uploaded audio call or manually submitted transcript record."""

    __tablename__ = "calls"
    __table_args__ = (
        Index("ix_calls_status_created_at", "status", "created_at"),
        Index("ix_calls_agent_name_created_at", "agent_name", "created_at"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    agent_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="audio_upload"
    )
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stored_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    storage_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    content_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    file_format: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    file_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", index=True
    )
    retention_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    purged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=True
    )

    transcript: Mapped[Optional["Transcript"]] = relationship(
        "Transcript",
        back_populates="call",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Transcript(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores full transcript text and timestamped/speaker-tagged segments."""

    __tablename__ = "transcripts"

    call_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("calls.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    full_text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    language_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    segments: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSONVariant, nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="faster_whisper"
    )
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    call: Mapped[Call] = relationship("Call", back_populates="transcript")
