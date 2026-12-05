"""Pydantic schemas for RAG policy document management, search, and retrieval logs."""

from datetime import datetime
from typing import Any, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field


class PolicyChunkResponse(BaseModel):
    """Individual policy text chunk stored in PostgreSQL and Qdrant."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    policy_id: uuid.UUID
    chunk_index: int
    content: str
    char_count: int
    token_estimate: int
    page_number: Optional[int] = None
    section_heading: Optional[str] = None
    vector_id: str
    created_at: datetime


class PolicyDocumentResponse(BaseModel):
    """Policy document metadata and indexing status."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    policy_key: str
    title: str
    category: str
    description: Optional[str] = None
    version: int
    is_latest: bool
    original_filename: str
    file_format: str
    file_size_bytes: int
    checksum_sha256: str
    cleaned_text_preview: Optional[str] = None
    chunk_count: int
    embedding_model: Optional[str] = None
    qdrant_collection: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PolicyDetailResponse(PolicyDocumentResponse):
    """Policy document metadata paired with its extracted chunks."""

    chunks: list[PolicyChunkResponse] = Field(default_factory=list)


class PolicyListResponse(BaseModel):
    """Paginated policy document list."""

    items: list[PolicyDocumentResponse]
    total: int
    limit: int
    offset: int


class PolicySearchRequest(BaseModel):
    """Semantic search request against Qdrant policy vectors."""

    query: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    min_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    latest_only: bool = True
    policy_id: Optional[uuid.UUID] = None
    source_context: str = Field(default="policy_search", max_length=64)


class RetrievedPolicyEvidence(BaseModel):
    """Single source-attributed policy chunk retrieved from Qdrant."""

    policy_id: uuid.UUID
    policy_key: str
    policy_title: str
    category: str
    version: int
    chunk_id: uuid.UUID
    chunk_index: int
    page_number: Optional[int] = None
    section_heading: Optional[str] = None
    score: float
    content: str


class PolicySearchResponse(BaseModel):
    """Semantic search output with explicit anti-hallucination evidence status."""

    query: str
    has_evidence: bool
    results_count: int
    min_score_applied: float
    notice: str
    results: list[RetrievedPolicyEvidence] = Field(default_factory=list)
    retrieval_id: Optional[uuid.UUID] = None


class PolicyRetrievalLogResponse(BaseModel):
    """Serialized retrieval history record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    query_text: str
    top_k: int
    min_score: float
    results_count: int
    has_evidence: bool
    retrieved_chunks: list[dict[str, Any]]
    source_context: str
    created_at: datetime
