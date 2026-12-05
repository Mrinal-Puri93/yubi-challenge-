"""Token-bucket API rate limiter with Redis backend and fast thread-safe local fallback."""

from dataclasses import dataclass
import math
import threading
import time
from typing import Optional

import redis

from app.core.config import Settings

_REDIS_TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_per_sec = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local requested = 1

local bucket = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(bucket[1])
local last_ts = tonumber(bucket[2])
if tokens == nil then
  tokens = capacity
  last_ts = now
else
  local delta = math.max(0, now - last_ts)
  tokens = math.min(capacity, tokens + delta * refill_per_sec)
  last_ts = now
end

local allowed = 0
local retry_after = 0
if tokens >= requested then
  tokens = tokens - requested
  allowed = 1
else
  retry_after = math.ceil((requested - tokens) / refill_per_sec)
end

redis.call('HSET', key, 'tokens', tokens, 'ts', last_ts)
redis.call('EXPIRE', key, 120)
return {allowed, math.floor(tokens), retry_after}
"""


@dataclass
class RateLimitDecision:
    """Result of evaluating a single API request against the token bucket."""

    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int
    backend: str


class RateLimiter:
    """Thread-safe hybrid Redis / in-memory token-bucket rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._redis_probe_lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}
        self._redis_client: Optional[redis.Redis] = None
        self._redis_retry_after_ts: float = 0.0
        self._redis_healthy: Optional[bool] = None

    def reset(self) -> None:
        """Clear local buckets and circuit-breaker state (used between test runs)."""
        with self._lock:
            self._buckets.clear()
        self._redis_healthy = None
        self._redis_retry_after_ts = 0.0

    def _get_redis(self, settings: Settings) -> Optional[redis.Redis]:
        now = time.monotonic()
        if self._redis_healthy is False and now < self._redis_retry_after_ts:
            return None

        # Single-flight non-blocking probe so thundering herds never stall waiting on Redis connect.
        if self._redis_healthy is None or (
            self._redis_healthy is False and now >= self._redis_retry_after_ts
        ):
            if not self._redis_probe_lock.acquire(blocking=False):
                return None
            try:
                client = redis.Redis.from_url(
                    settings.redis_url,
                    socket_connect_timeout=0.05,
                    socket_timeout=0.05,
                    retry_on_timeout=False,
                )
                client.ping()
                self._redis_client = client
                self._redis_healthy = True
                return client
            except Exception:
                self._redis_client = None
                self._redis_healthy = False
                self._redis_retry_after_ts = time.monotonic() + 60.0
                return None
            finally:
                self._redis_probe_lock.release()

        return self._redis_client

    def _check_memory(
        self, key: str, *, capacity: int, refill_per_sec: float
    ) -> RateLimitDecision:
        now = time.monotonic()
        with self._lock:
            tokens, last_ts = self._buckets.get(key, (float(capacity), now))
            elapsed = max(0.0, now - last_ts)
            tokens = min(float(capacity), tokens + elapsed * refill_per_sec)
            if tokens >= 1.0:
                tokens -= 1.0
                self._buckets[key] = (tokens, now)
                return RateLimitDecision(
                    allowed=True,
                    limit=capacity,
                    remaining=int(tokens),
                    retry_after_seconds=0,
                    backend="memory",
                )

            self._buckets[key] = (tokens, now)
            retry_after = max(1, int(math.ceil((1.0 - tokens) / refill_per_sec)))
            return RateLimitDecision(
                allowed=False,
                limit=capacity,
                remaining=0,
                retry_after_seconds=retry_after,
                backend="memory",
            )

    def check(
        self, client_id: str, scope: str, settings: Settings
    ) -> RateLimitDecision:
        """Evaluate rate limit for a client identifier and scope ('api' or 'upload')."""
        per_min = (
            settings.rate_limit_upload_per_minute
            if scope == "upload"
            else settings.rate_limit_requests_per_minute
        )
        capacity = (
            max(1, min(settings.rate_limit_burst, per_min))
            if scope == "upload"
            else max(1, settings.rate_limit_burst)
        )
        capacity = max(capacity, min(per_min, settings.rate_limit_burst))
        refill_per_sec = max(0.1, float(per_min) / 60.0)
        bucket_key = f"voiceguard:rl:{scope}:{client_id}"

        client = self._get_redis(settings)
        if client is not None:
            try:
                res = client.eval(
                    _REDIS_TOKEN_BUCKET_LUA,
                    1,
                    bucket_key,
                    capacity,
                    refill_per_sec,
                    time.time(),
                )
                return RateLimitDecision(
                    allowed=bool(int(res[0])),
                    limit=capacity,
                    remaining=max(0, int(res[1])),
                    retry_after_seconds=max(0, int(res[2])),
                    backend="redis",
                )
            except Exception:
                self._redis_healthy = False
                self._redis_client = None
                self._redis_retry_after_ts = time.monotonic() + 60.0

        return self._check_memory(
            bucket_key, capacity=capacity, refill_per_sec=refill_per_sec
        )


rate_limiter = RateLimiter()
