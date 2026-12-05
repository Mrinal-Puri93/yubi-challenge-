"""Policy document management, versioning, RAG indexing, and semantic retrieval service."""

import re
from typing import Optional
import uuid

from fastapi import UploadFile
from qdrant_client import QdrantClient
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.exceptions import NotFoundException
from app.core.logging import get_logger
from app.models.policy import PolicyChunk, PolicyDocument, PolicyRetrievalLog
from app.schemas.policy import (
    PolicyChunkResponse,
    PolicyDetailResponse,
    PolicyDocumentResponse,
    PolicyListResponse,
    PolicyRetrievalLogResponse,
    PolicySearchRequest,
    PolicySearchResponse,
    RetrievedPolicyEvidence,
)
from app.services.rag.chunker import split_pages_into_chunks
from app.services.rag.embedder import embed_texts, get_embedding_dimension
from app.services.rag.qdrant_store import (
    delete_policy_vectors,
    ensure_policy_collection,
    mark_policy_versions_not_latest,
    search_policy_vectors,
    set_policy_latest_flag,
    upsert_policy_vectors,
)
from app.services.rag.text_extractor import (
    extract_policy_pages,
    resolve_policy_file_path,
    save_uploaded_policy_file,
)

logger = get_logger(__name__)

NO_EVIDENCE_NOTICE = (
    "No relevant policy evidence was retrieved above the relevance threshold. "
    "No policy rules have been inferred or invented."
)


def _slugify_policy_key(raw_value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", raw_value.lower()).strip("-")
    return slug[:110] or f"policy-{uuid.uuid4().hex[:8]}"


def get_policy_or_404(db: Session, policy_id: uuid.UUID) -> PolicyDocument:
    """Fetch a PolicyDocument with its PolicyChunk list or raise NotFoundException."""
    stmt = (
        select(PolicyDocument)
        .options(joinedload(PolicyDocument.chunks))
        .where(PolicyDocument.id == policy_id)
        .execution_options(populate_existing=True)
    )
    policy = db.scalar(stmt)
    if policy is None:
        raise NotFoundException(f"Policy document '{policy_id}' not found.")
    return policy


def _index_policy_document(
    db: Session,
    policy: PolicyDocument,
    settings: Settings,
    *,
    qdrant_client: Optional[QdrantClient] = None,
) -> PolicyDocument:
    """Extract, clean, chunk, embed, and store vectors for a PolicyDocument."""
    file_path = resolve_policy_file_path(policy.storage_path, settings)
    pages = extract_policy_pages(file_path, policy.file_format)
    combined_preview = "\n\n".join(p.text for p in pages)[:1500]
    text_chunks = split_pages_into_chunks(
        pages,
        chunk_size=settings.policy_chunk_size,
        chunk_overlap=settings.policy_chunk_overlap,
    )

    chunk_texts = [c.content for c in text_chunks]
    embeddings = embed_texts(chunk_texts, settings.embedding_model_name)
    vector_dim = (
        len(embeddings[0])
        if embeddings
        else get_embedding_dimension(settings.embedding_model_name)
    )

    collection_name = settings.qdrant_policy_collection
    ensure_policy_collection(
        collection_name,
        vector_dim,
        settings,
        client=qdrant_client,
    )

    # Clear any prior chunks/vectors when reindexing an existing document
    delete_policy_vectors(collection_name, policy.id, settings, client=qdrant_client)
    for existing_chunk in list(policy.chunks):
        db.delete(existing_chunk)
    db.flush()

    points_data: list[dict] = []
    for chunk_obj, vector in zip(text_chunks, embeddings):
        chunk_uuid = uuid.uuid4()
        vector_id = str(chunk_uuid)
        db_chunk = PolicyChunk(
            id=chunk_uuid,
            policy_id=policy.id,
            chunk_index=chunk_obj.chunk_index,
            content=chunk_obj.content,
            char_count=chunk_obj.char_count,
            token_estimate=chunk_obj.token_estimate,
            page_number=chunk_obj.page_number,
            section_heading=chunk_obj.section_heading,
            vector_id=vector_id,
        )
        db.add(db_chunk)

        points_data.append(
            {
                "id": vector_id,
                "vector": vector,
                "payload": {
                    "policy_id": str(policy.id),
                    "policy_key": policy.policy_key,
                    "policy_title": policy.title,
                    "category": policy.category,
                    "version": policy.version,
                    "is_latest": policy.is_latest,
                    "chunk_id": vector_id,
                    "chunk_index": chunk_obj.chunk_index,
                    "page_number": chunk_obj.page_number,
                    "section_heading": chunk_obj.section_heading,
                    "content": chunk_obj.content,
                },
            }
        )

    upsert_policy_vectors(
        collection_name,
        points_data,
        settings,
        client=qdrant_client,
    )
    if policy.is_latest:
        mark_policy_versions_not_latest(
            collection_name,
            policy.policy_key,
            policy.id,
            settings,
            client=qdrant_client,
        )

    policy.cleaned_text_preview = combined_preview
    policy.chunk_count = len(text_chunks)
    policy.embedding_model = settings.embedding_model_name
    policy.qdrant_collection = collection_name
    policy.status = "indexed"
    policy.error_message = None

    db.commit()
    return get_policy_or_404(db, policy.id)


async def upload_and_index_policy(
    db: Session,
    upload: UploadFile,
    settings: Settings,
    *,
    title: Optional[str] = None,
    policy_key: Optional[str] = None,
    category: str = "General",
    description: Optional[str] = None,
    qdrant_client: Optional[QdrantClient] = None,
) -> PolicyDocument:
    """Upload a PDF/TXT policy document, assign version, and index into PostgreSQL + Qdrant."""
    stored = await save_uploaded_policy_file(upload, settings)

    resolved_title = (title or "").strip() or stored.original_filename.rsplit(".", 1)[0]
    resolved_key = _slugify_policy_key(policy_key or resolved_title)

    max_version = db.scalar(
        select(func.max(PolicyDocument.version)).where(
            PolicyDocument.policy_key == resolved_key
        )
    )
    next_version = int(max_version or 0) + 1

    # Demote previous versions of the same policy_key before inserting the new latest version
    db.execute(
        update(PolicyDocument)
        .where(PolicyDocument.policy_key == resolved_key)
        .values(is_latest=False)
    )

    policy = PolicyDocument(
        policy_key=resolved_key,
        title=resolved_title,
        category=(category or "").strip() or "General",
        description=(description or "").strip() or None,
        version=next_version,
        is_latest=True,
        original_filename=stored.original_filename,
        stored_filename=stored.stored_filename,
        storage_path=stored.relative_path,
        file_format=stored.file_format,
        file_size_bytes=stored.file_size_bytes,
        checksum_sha256=stored.checksum_sha256,
        status="processing",
    )
    db.add(policy)
    db.flush()

    try:
        return _index_policy_document(
            db,
            policy,
            settings,
            qdrant_client=qdrant_client,
        )
    except Exception as exc:
        logger.exception("Policy indexing failed for policy_id=%s: %s", policy.id, exc)
        policy.status = "failed"
        policy.error_message = str(exc)
        db.commit()
        raise


def reindex_policy(
    db: Session,
    policy_id: uuid.UUID,
    settings: Settings,
    *,
    qdrant_client: Optional[QdrantClient] = None,
) -> PolicyDocument:
    """Re-extract, re-chunk, and re-embed an existing stored policy document."""
    policy = get_policy_or_404(db, policy_id)
    return _index_policy_document(db, policy, settings, qdrant_client=qdrant_client)


def list_policies(
    db: Session,
    *,
    latest_only: bool = False,
    category: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> PolicyListResponse:
    """List policy documents with optional latest-version, category, and text filters."""
    conditions = []
    if latest_only:
        conditions.append(PolicyDocument.is_latest.is_(True))
    if category and category != "all":
        conditions.append(PolicyDocument.category == category)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                PolicyDocument.title.ilike(pattern),
                PolicyDocument.policy_key.ilike(pattern),
                PolicyDocument.category.ilike(pattern),
                PolicyDocument.original_filename.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count(PolicyDocument.id)).where(*conditions)) or 0)
    stmt = (
        select(PolicyDocument)
        .where(*conditions)
        .order_by(PolicyDocument.created_at.desc(), PolicyDocument.version.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(stmt).all())
    return PolicyListResponse(
        items=[PolicyDocumentResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def delete_policy(
    db: Session,
    policy_id: uuid.UUID,
    settings: Settings,
    *,
    qdrant_client: Optional[QdrantClient] = None,
) -> None:
    """Delete a policy document from Qdrant, local disk, and PostgreSQL."""
    policy = get_policy_or_404(db, policy_id)
    collection_name = policy.qdrant_collection or settings.qdrant_policy_collection
    policy_key = policy.policy_key
    was_latest = policy.is_latest

    delete_policy_vectors(collection_name, policy.id, settings, client=qdrant_client)

    try:
        disk_file = resolve_policy_file_path(policy.storage_path, settings)
        disk_file.unlink(missing_ok=True)
    except NotFoundException:
        pass

    db.delete(policy)
    db.flush()

    if was_latest:
        next_latest = db.scalar(
            select(PolicyDocument)
            .where(PolicyDocument.policy_key == policy_key)
            .order_by(PolicyDocument.version.desc())
            .limit(1)
        )
        if next_latest is not None:
            next_latest.is_latest = True
            set_policy_latest_flag(
                collection_name,
                next_latest.id,
                True,
                settings,
                client=qdrant_client,
            )

    db.commit()


def search_policies(
    db: Session,
    payload: PolicySearchRequest,
    settings: Settings,
    *,
    qdrant_client: Optional[QdrantClient] = None,
) -> PolicySearchResponse:
    """Run semantic search over indexed policy chunks and record retrieval history."""
    min_score = (
        payload.min_score
        if payload.min_score is not None
        else settings.policy_min_relevance_score
    )
    query_text = payload.query.strip()
    query_vector = embed_texts([query_text], settings.embedding_model_name)[0]

    raw_matches = search_policy_vectors(
        settings.qdrant_policy_collection,
        query_vector,
        top_k=payload.top_k,
        score_threshold=min_score,
        latest_only=payload.latest_only,
        policy_id=payload.policy_id,
        settings=settings,
        client=qdrant_client,
    )

    evidence_items: list[RetrievedPolicyEvidence] = []
    log_entries: list[dict] = []

    for match in raw_matches:
        meta = match["payload"]
        try:
            policy_uuid = uuid.UUID(str(meta["policy_id"]))
            chunk_uuid = uuid.UUID(str(meta.get("chunk_id") or match["id"]))
        except (KeyError, ValueError):
            continue

        item = RetrievedPolicyEvidence(
            policy_id=policy_uuid,
            policy_key=str(meta.get("policy_key", "")),
            policy_title=str(meta.get("policy_title", "Untitled Policy")),
            category=str(meta.get("category", "General")),
            version=int(meta.get("version", 1)),
            chunk_id=chunk_uuid,
            chunk_index=int(meta.get("chunk_index", 0)),
            page_number=meta.get("page_number"),
            section_heading=meta.get("section_heading"),
            score=float(match["score"]),
            content=str(meta.get("content", "")),
        )
        evidence_items.append(item)
        log_entries.append(
            {
                "policy_id": str(item.policy_id),
                "policy_title": item.policy_title,
                "version": item.version,
                "chunk_id": str(item.chunk_id),
                "chunk_index": item.chunk_index,
                "page_number": item.page_number,
                "score": item.score,
                "snippet": item.content[:240],
            }
        )

    has_evidence = len(evidence_items) > 0
    notice = (
        f"Retrieved {len(evidence_items)} source-attributed policy chunk(s)."
        if has_evidence
        else NO_EVIDENCE_NOTICE
    )

    retrieval_log = PolicyRetrievalLog(
        query_text=query_text,
        top_k=payload.top_k,
        min_score=min_score,
        results_count=len(evidence_items),
        has_evidence=has_evidence,
        retrieved_chunks=log_entries,
        source_context=payload.source_context,
    )
    db.add(retrieval_log)
    db.commit()
    db.refresh(retrieval_log)

    return PolicySearchResponse(
        query=query_text,
        has_evidence=has_evidence,
        results_count=len(evidence_items),
        min_score_applied=min_score,
        notice=notice,
        results=evidence_items,
        retrieval_id=retrieval_log.id,
    )


def retrieve_policy_evidence(
    db: Session,
    settings: Settings,
    *,
    query: str,
    top_k: int = 5,
    min_score: Optional[float] = None,
    source_context: str = "safety_evaluation",
    qdrant_client: Optional[QdrantClient] = None,
) -> PolicySearchResponse:
    """Integration hook connecting RAG policy evidence to the Phase 5 safety evaluation engine."""
    return search_policies(
        db,
        PolicySearchRequest(
            query=query,
            top_k=top_k,
            min_score=min_score,
            latest_only=True,
            source_context=source_context,
        ),
        settings,
        qdrant_client=qdrant_client,
    )


def list_retrieval_history(
    db: Session,
    *,
    limit: int = 20,
    offset: int = 0,
) -> list[PolicyRetrievalLogResponse]:
    """Return recent semantic retrieval logs newest first."""
    stmt = (
        select(PolicyRetrievalLog)
        .order_by(PolicyRetrievalLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.scalars(stmt).all())
    return [PolicyRetrievalLogResponse.model_validate(r) for r in rows]


def serialize_policy_detail(policy: PolicyDocument) -> PolicyDetailResponse:
    """Convert PolicyDocument + PolicyChunk rows into PolicyDetailResponse."""
    base = PolicyDocumentResponse.model_validate(policy)
    return PolicyDetailResponse(
        **base.model_dump(),
        chunks=[PolicyChunkResponse.model_validate(c) for c in (policy.chunks or [])],
    )
