"""Qdrant vector database operations for policy chunk indexing and retrieval."""

from typing import Any, Optional
import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableException
from app.core.logging import get_logger
from app.services.qdrant_service import get_qdrant_client

logger = get_logger(__name__)


def _client(settings: Settings) -> QdrantClient:
    try:
        return get_qdrant_client()
    except Exception as exc:
        raise ServiceUnavailableException(
            f"Unable to initialize Qdrant client at {settings.qdrant_url}.",
            details={"qdrant_url": settings.qdrant_url},
        ) from exc


def assert_qdrant_ready(
    qdrant: QdrantClient, settings: Settings
) -> set[str]:
    """Verify Qdrant API readiness before executing vector operations and return collection names."""
    try:
        collections = qdrant.get_collections()
        return {col.name for col in collections.collections}
    except Exception as exc:
        logger.error("Qdrant readiness check failed (%s): %s", settings.qdrant_url, exc)
        raise ServiceUnavailableException(
            "Qdrant vector database is unavailable.",
            details={"qdrant_url": settings.qdrant_url, "error": type(exc).__name__},
        ) from exc


def ensure_policy_collection(
    collection_name: str,
    vector_size: int,
    settings: Settings,
    *,
    client: Optional[QdrantClient] = None,
) -> None:
    """Create the Qdrant policy vector collection if it does not already exist."""
    qdrant = client or _client(settings)
    try:
        existing = assert_qdrant_ready(qdrant, settings)
        if collection_name not in existing:
            logger.info(
                "Creating Qdrant collection=%s vector_size=%s",
                collection_name,
                vector_size,
            )
            qdrant.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
    except ServiceUnavailableException:
        raise
    except Exception as exc:
        logger.exception("Qdrant collection check/creation failed: %s", exc)
        raise ServiceUnavailableException(
            "Qdrant vector database is unavailable.",
            details={"collection": collection_name, "error": type(exc).__name__},
        ) from exc


def upsert_policy_vectors(
    collection_name: str,
    points_data: list[dict[str, Any]],
    settings: Settings,
    *,
    client: Optional[QdrantClient] = None,
) -> None:
    """Upsert policy chunk vectors and metadata payloads into Qdrant."""
    if not points_data:
        return

    qdrant = client or _client(settings)
    assert_qdrant_ready(qdrant, settings)
    points = [
        PointStruct(
            id=item["id"],
            vector=item["vector"],
            payload=item["payload"],
        )
        for item in points_data
    ]
    try:
        qdrant.upsert(collection_name=collection_name, points=points, wait=True)
    except Exception as exc:
        logger.exception("Qdrant upsert failed: %s", exc)
        raise ServiceUnavailableException(
            "Failed to store policy embeddings in Qdrant.",
            details={"collection": collection_name, "error": type(exc).__name__},
        ) from exc


def mark_policy_versions_not_latest(
    collection_name: str,
    policy_key: str,
    exclude_policy_id: uuid.UUID,
    settings: Settings,
    *,
    client: Optional[QdrantClient] = None,
) -> None:
    """Mark older indexed versions of a policy_key as is_latest=False in Qdrant."""
    qdrant = client or _client(settings)
    try:
        existing = {col.name for col in qdrant.get_collections().collections}
        if collection_name not in existing:
            return
        version_filter = Filter(
            must=[FieldCondition(key="policy_key", match=MatchValue(value=policy_key))],
            must_not=[
                FieldCondition(
                    key="policy_id", match=MatchValue(value=str(exclude_policy_id))
                )
            ],
        )
        qdrant.set_payload(
            collection_name=collection_name,
            payload={"is_latest": False},
            points=FilterSelector(filter=version_filter),
        )
    except Exception as exc:
        logger.warning("Failed to update Qdrant version payload for %s: %s", policy_key, exc)


def set_policy_latest_flag(
    collection_name: str,
    policy_id: uuid.UUID,
    is_latest: bool,
    settings: Settings,
    *,
    client: Optional[QdrantClient] = None,
) -> None:
    """Set is_latest payload flag for all vectors belonging to a policy_id."""
    qdrant = client or _client(settings)
    try:
        existing = {col.name for col in qdrant.get_collections().collections}
        if collection_name not in existing:
            return
        qdrant.set_payload(
            collection_name=collection_name,
            payload={"is_latest": is_latest},
            points=FilterSelector(
                filter=Filter(
                    must=[
                        FieldCondition(
                            key="policy_id", match=MatchValue(value=str(policy_id))
                        )
                    ]
                )
            ),
        )
    except Exception as exc:
        logger.warning("Failed to set is_latest=%s for %s: %s", is_latest, policy_id, exc)


def delete_policy_vectors(
    collection_name: str,
    policy_id: uuid.UUID,
    settings: Settings,
    *,
    client: Optional[QdrantClient] = None,
) -> None:
    """Delete all vectors belonging to a specific policy document ID from Qdrant."""
    qdrant = client or _client(settings)
    try:
        existing = {col.name for col in qdrant.get_collections().collections}
        if collection_name not in existing:
            return
        policy_filter = Filter(
            must=[FieldCondition(key="policy_id", match=MatchValue(value=str(policy_id)))]
        )
        qdrant.delete(
            collection_name=collection_name,
            points_selector=FilterSelector(filter=policy_filter),
            wait=True,
        )
    except Exception as exc:
        logger.exception("Qdrant delete failed for policy_id=%s: %s", policy_id, exc)
        raise ServiceUnavailableException(
            "Failed to remove policy vectors from Qdrant.",
            details={"policy_id": str(policy_id), "error": type(exc).__name__},
        ) from exc


def search_policy_vectors(
    collection_name: str,
    query_vector: list[float],
    *,
    top_k: int,
    score_threshold: float,
    latest_only: bool = True,
    policy_id: Optional[uuid.UUID] = None,
    settings: Settings,
    client: Optional[QdrantClient] = None,
) -> list[dict[str, Any]]:
    """Query Qdrant for semantically matching policy chunks above score_threshold."""
    qdrant = client or _client(settings)
    try:
        existing = {col.name for col in qdrant.get_collections().collections}
        if collection_name not in existing:
            return []

        must_conditions: list[FieldCondition] = []
        if latest_only:
            must_conditions.append(
                FieldCondition(key="is_latest", match=MatchValue(value=True))
            )
        if policy_id is not None:
            must_conditions.append(
                FieldCondition(key="policy_id", match=MatchValue(value=str(policy_id)))
            )

        query_filter = Filter(must=must_conditions) if must_conditions else None
        result = qdrant.query_points(
            collection_name=collection_name,
            query=query_vector,
            query_filter=query_filter,
            limit=top_k,
            score_threshold=score_threshold,
            with_payload=True,
        )

        matches: list[dict[str, Any]] = []
        for point in result.points:
            payload = dict(point.payload or {})
            matches.append(
                {
                    "id": str(point.id),
                    "score": round(float(point.score), 4),
                    "payload": payload,
                }
            )
        return matches
    except ServiceUnavailableException:
        raise
    except Exception as exc:
        logger.exception("Qdrant search failed: %s", exc)
        raise ServiceUnavailableException(
            "Qdrant vector search failed.",
            details={"collection": collection_name, "error": type(exc).__name__},
        ) from exc
