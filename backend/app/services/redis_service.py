"""Redis client factory and connectivity check."""

from functools import lru_cache

from redis import Redis

from app.core.config import get_settings


@lru_cache
def get_redis_client() -> Redis:
    """Return a cached synchronous Redis client."""
    settings = get_settings()
    return Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=settings.health_check_timeout,
        socket_timeout=settings.health_check_timeout,
    )


def ping_redis() -> str:
    """Ping Redis and verify a PONG response."""
    client = get_redis_client()
    if not client.ping():
        raise ConnectionError("Redis did not respond to PING")
    return "Redis PING/PONG verified"
