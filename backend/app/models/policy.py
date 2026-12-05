"""ORM models for RAG Policy Intelligence (Phase 4)."""

from typing import Any, Optional
import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class PolicyDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores uploaded policy document metadata and versioning state."""

    __tablename__ = "policy_documents"

    policy_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False, default="General")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    cleaned_text_preview: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding_model: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    qdrant_collection: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="indexed")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    chunks: Mapped[list["PolicyChunk"]] = relationship(
        "PolicyChunk",
        back_populates="policy",
        cascade="all, delete-orphan",
        order_by="PolicyChunk.chunk_index.asc()",
    )


class PolicyChunk(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores individual cleaned text chunks linked 1:1 to Qdrant vector points."""

    __tablename__ = "policy_chunks"

    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("policy_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    token_estimate: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_heading: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    vector_id: Mapped[str] = mapped_column(String(64), nullable=False)

    policy: Mapped[PolicyDocument] = relationship("PolicyDocument", back_populates="chunks")


class PolicyRetrievalLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks semantic search queries, retrieved evidence chunks, and relevance scores."""

    __tablename__ = "policy_retrievals"

    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False)
    min_score: Mapped[float] = mapped_column(Float, nullable=False)
    results_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_evidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retrieved_chunks: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONVariant, nullable=False, default=list
    )
    source_context: Mapped[str] = mapped_column(
        String(64), nullable=False, default="policy_search"
    )
