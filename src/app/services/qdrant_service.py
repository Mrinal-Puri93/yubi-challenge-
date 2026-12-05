"""Qdrant vector database client factory (HTTP server or embedded local disk) and connectivity check."""

from functools import lru_cache
from pathlib import Path

from qdrant_client import QdrantClient

from app.core.config import BACKEND_DIR, get_settings


@lru_cache
def get_qdrant_client() -> QdrantClient:
    """Return a cached Qdrant HTTP or embedded local-disk client."""
    settings = get_settings()
    url = settings.qdrant_url
    if url == ":memory:":
        return QdrantClient(location=":memory:")
    if url.startswith("local://"):
        rel = url[len("local://"):].lstrip("/") or "storage/qdrant_local"
        path = (BACKEND_DIR / rel).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return QdrantClient(path=str(path))
    return QdrantClient(
        url=url,
        api_key=settings.qdrant_api_key or None,
        timeout=settings.health_check_timeout,
    )


def ping_qdrant() -> str:
    """Verify Qdrant reachability by listing collections."""
    client = get_qdrant_client()
    collections = client.get_collections()
    count = len(collections.collections)
    return f"Qdrant connected ({count} collection{'s' if count != 1 else ''})"
