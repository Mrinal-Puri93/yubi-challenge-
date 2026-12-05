"""Thread-safe in-process performance telemetry for HTTP latency, DB queries, and queues."""

from collections import defaultdict, deque
from dataclasses import dataclass, field
import math
import threading
import time
from typing import Any


def _percentile(sorted_vals: list[float], pct: float) -> float:
    """Calculate percentile from a pre-sorted non-empty list using linear interpolation."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 3)
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(sorted_vals[int(k)], 3)
    d0 = sorted_vals[f] * (c - k)
    d1 = sorted_vals[c] * (k - f)
    return round(d0 + d1, 3)


def summarize_samples(samples: list[float]) -> dict[str, Any]:
    """Compute count, min, avg, p50, p95, p99, max for a list of millisecond timings."""
    if not samples:
        return {
            "count": 0,
            "min_ms": 0.0,
            "avg_ms": 0.0,
            "p50_ms": 0.0,
            "p95_ms": 0.0,
            "p99_ms": 0.0,
            "max_ms": 0.0,
        }
    ordered = sorted(samples)
    total = sum(ordered)
    return {
        "count": len(ordered),
        "min_ms": round(ordered[0], 3),
        "avg_ms": round(total / len(ordered), 3),
        "p50_ms": _percentile(ordered, 50.0),
        "p95_ms": _percentile(ordered, 95.0),
        "p99_ms": _percentile(ordered, 99.0),
        "max_ms": round(ordered[-1], 3),
    }


@dataclass
class PerformanceMetricsStore:
    """Rolling telemetry collector safe for multi-threaded Uvicorn and worker processes."""

    window_size: int = 5000
    slow_query_threshold_ms: float = 100.0
    _lock: threading.Lock = field(default_factory=threading.Lock)
    started_at: float = field(default_factory=time.time)

    # HTTP request counters & latencies
    total_requests: int = 0
    error_requests: int = 0
    rate_limited_requests: int = 0
    status_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    http_latencies: deque[float] = field(default_factory=lambda: deque(maxlen=5000))
    route_latencies: dict[str, deque[float]] = field(
        default_factory=lambda: defaultdict(lambda: deque(maxlen=1000))
    )
    route_errors: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    # DB query telemetry
    db_query_count: int = 0
    slow_query_count: int = 0
    db_query_latencies: deque[float] = field(default_factory=lambda: deque(maxlen=5000))

    # Queue & worker execution telemetry
    queue_enqueued: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    queue_completed: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    queue_retried: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    queue_dead_lettered: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    queue_processing_ms: dict[str, deque[float]] = field(
        default_factory=lambda: defaultdict(lambda: deque(maxlen=2000))
    )
    queue_wait_ms: dict[str, deque[float]] = field(
        default_factory=lambda: defaultdict(lambda: deque(maxlen=2000))
    )

    def reset(self) -> None:
        """Reset counters and rolling windows before a fresh load benchmark."""
        with self._lock:
            self.started_at = time.time()
            self.total_requests = 0
            self.error_requests = 0
            self.rate_limited_requests = 0
            self.status_counts.clear()
            self.http_latencies.clear()
            self.route_latencies.clear()
            self.route_errors.clear()
            self.db_query_count = 0
            self.slow_query_count = 0
            self.db_query_latencies.clear()
            self.queue_enqueued.clear()
            self.queue_completed.clear()
            self.queue_retried.clear()
            self.queue_dead_lettered.clear()
            self.queue_processing_ms.clear()
            self.queue_wait_ms.clear()

    def record_http_request(
        self, method: str, path: str, status_code: int, duration_ms: float
    ) -> None:
        route_key = f"{method.upper()} {path}"
        with self._lock:
            self.total_requests += 1
            self.status_counts[str(status_code)] += 1
            self.http_latencies.append(duration_ms)
            self.route_latencies[route_key].append(duration_ms)
            if status_code == 429:
                self.rate_limited_requests += 1
            elif status_code >= 500:
                self.error_requests += 1
                self.route_errors[route_key] += 1

    def record_db_query(self, duration_ms: float) -> None:
        with self._lock:
            self.db_query_count += 1
            if duration_ms >= self.slow_query_threshold_ms:
                self.slow_query_count += 1
            self.db_query_latencies.append(duration_ms)

    def record_queue_enqueued(self, queue_name: str) -> None:
        with self._lock:
            self.queue_enqueued[queue_name] += 1

    def record_queue_completed(
        self, queue_name: str, processing_ms: float, queue_wait_ms: float = 0.0
    ) -> None:
        with self._lock:
            self.queue_completed[queue_name] += 1
            self.queue_processing_ms[queue_name].append(processing_ms)
            self.queue_wait_ms[queue_name].append(queue_wait_ms)

    def record_queue_retry(self, queue_name: str) -> None:
        with self._lock:
            self.queue_retried[queue_name] += 1

    def record_queue_dlq(self, queue_name: str) -> None:
        with self._lock:
            self.queue_dead_lettered[queue_name] += 1

    def snapshot(self) -> dict[str, Any]:
        """Return a consistent snapshot of all performance telemetry."""
        with self._lock:
            uptime_sec = max(0.001, time.time() - self.started_at)
            http_summary = summarize_samples(list(self.http_latencies))
            db_summary = summarize_samples(list(self.db_query_latencies))

            routes: dict[str, Any] = {}
            for route, samples in self.route_latencies.items():
                summary = summarize_samples(list(samples))
                summary["server_errors"] = self.route_errors.get(route, 0)
                routes[route] = summary

            queues: dict[str, Any] = {}
            all_queue_names = set(
                list(self.queue_enqueued.keys())
                + list(self.queue_completed.keys())
                + list(self.queue_retried.keys())
                + list(self.queue_dead_lettered.keys())
            )
            for qname in sorted(all_queue_names):
                queues[qname] = {
                    "enqueued": self.queue_enqueued.get(qname, 0),
                    "completed": self.queue_completed.get(qname, 0),
                    "retried": self.queue_retried.get(qname, 0),
                    "dead_lettered": self.queue_dead_lettered.get(qname, 0),
                    "processing_ms": summarize_samples(
                        list(self.queue_processing_ms.get(qname, []))
                    ),
                    "queue_wait_ms": summarize_samples(
                        list(self.queue_wait_ms.get(qname, []))
                    ),
                }

            rps = round(self.total_requests / uptime_sec, 3)
            error_rate = (
                round(self.error_requests / self.total_requests, 6)
                if self.total_requests > 0
                else 0.0
            )
            return {
                "uptime_seconds": round(uptime_sec, 3),
                "requests": {
                    "total": self.total_requests,
                    "server_errors_5xx": self.error_requests,
                    "rate_limited_429": self.rate_limited_requests,
                    "error_rate": error_rate,
                    "throughput_rps": rps,
                    "status_counts": dict(self.status_counts),
                    "latency_ms": http_summary,
                },
                "database": {
                    "total_queries": self.db_query_count,
                    "slow_queries": self.slow_query_count,
                    "slow_query_threshold_ms": self.slow_query_threshold_ms,
                    "query_latency_ms": db_summary,
                },
                "queues": queues,
                "routes": routes,
            }


metrics_store = PerformanceMetricsStore()
