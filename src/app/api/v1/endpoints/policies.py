"""RAG Policy Intelligence endpoints: upload, versioning, search, reindex, and history."""

from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import require_roles
from app.db.session import get_db
from app.schemas.policy import (
    PolicyDetailResponse,
    PolicyListResponse,
    PolicyRetrievalLogResponse,
    PolicySearchRequest,
    PolicySearchResponse,
)
from app.services import policy_service

router = APIRouter(prefix="/policies", tags=["Policies & RAG Intelligence"])


@router.post(
    "/upload",
    response_model=PolicyDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a PDF or TXT policy document",
)
async def upload_policy(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    policy_key: Optional[str] = Form(default=None),
    category: str = Form(default="General"),
    description: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> PolicyDetailResponse:
    """Extract, clean, chunk, embed, and store a policy document in Qdrant and PostgreSQL."""
    policy = await policy_service.upload_and_index_policy(
        db,
        file,
        settings,
        title=title,
        policy_key=policy_key,
        category=category,
        description=description,
    )
    return policy_service.serialize_policy_detail(policy)


@router.get(
    "",
    response_model=PolicyListResponse,
    summary="List uploaded policy documents and versions",
)
def list_policies(
    latest_only: bool = Query(default=False),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PolicyListResponse:
    """List policy documents stored in PostgreSQL with optional filters."""
    return policy_service.list_policies(
        db,
        latest_only=latest_only,
        category=category,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/history",
    response_model=list[PolicyRetrievalLogResponse],
    summary="List semantic policy retrieval history",
)
def get_retrieval_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[PolicyRetrievalLogResponse]:
    """Return logged policy semantic search queries and retrieved source chunks."""
    return policy_service.list_retrieval_history(db, limit=limit, offset=offset)


@router.post(
    "/search",
    response_model=PolicySearchResponse,
    summary="Semantic search over indexed policy documents",
)
def search_policies(
    payload: PolicySearchRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PolicySearchResponse:
    """Search Qdrant for relevant policy chunks with source attribution and no hallucination."""
    return policy_service.search_policies(db, payload, settings)


@router.get(
    "/{policy_id}",
    response_model=PolicyDetailResponse,
    summary="Get policy document metadata and extracted chunks",
)
def get_policy_detail(
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> PolicyDetailResponse:
    """Return policy metadata and all indexed chunks."""
    policy = policy_service.get_policy_or_404(db, policy_id)
    return policy_service.serialize_policy_detail(policy)


@router.post(
    "/{policy_id}/reindex",
    response_model=PolicyDetailResponse,
    summary="Re-extract, re-chunk, and re-embed an existing policy document",
)
def reindex_policy(
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin", "operator")),
) -> PolicyDetailResponse:
    """Rebuild chunks and Qdrant embeddings for a stored policy document."""
    policy = policy_service.reindex_policy(db, policy_id, settings)
    return policy_service.serialize_policy_detail(policy)


@router.delete(
    "/{policy_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a policy document and its Qdrant vectors",
)
def delete_policy(
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _principal=Depends(require_roles("admin")),
) -> Response:
    """Remove a policy document from Qdrant, local disk, and PostgreSQL."""
    policy_service.delete_policy(db, policy_id, settings)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
