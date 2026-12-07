from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

REQUEST_COUNT = Counter(
    "http_requests_total",
    "HTTP requests processed",
    ["method", "path", "status"],
)
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
ORDERS_CREATED = Counter(
    "orders_created_total",
    "Orders created",
    ["status"],
)
SLOT_FULL = Counter(
    "slot_full_total",
    "Slot reservation rejected because the slot is full",
    ["store_id"],
)
SLOT_MISMATCH = Gauge(
    "slot_capacity_mismatch",
    "Slots whose used counter does not match active orders",
)


def observe_request(method: str, path: str, status: int, seconds: float) -> None:
    REQUEST_COUNT.labels(method, path, str(status)).inc()
    REQUEST_DURATION.labels(method, path).observe(seconds)
