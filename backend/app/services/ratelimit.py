"""Small sliding-window rate limiter for the unauthenticated endpoints (login, register, eval token).

In-memory, so each server process counts separately. That is enough to stop password guessing and
account spam from one client; use a shared store (Redis) if you run many replicas.
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from backend.app.config import get_settings
from backend.app.services.errors import DomainError

_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def client_ip(request: Request) -> str:
    if get_settings().trust_proxy_headers and (forwarded := request.headers.get("x-forwarded-for")):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check(key: str, limit: int, window: float = 60.0) -> None:
    """Record one hit; raise RATE_LIMITED if this key exceeded `limit` hits in `window` seconds."""
    now = time.monotonic()
    with _lock:
        hits = _hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= limit:
            retry = max(1, int(window - (now - hits[0])))
            raise DomainError("RATE_LIMITED", f"Too many attempts. Try again in {retry} seconds.", {"retry_after": retry})
        hits.append(now)
        if len(_hits) > 10_000:  # forget idle keys
            for stale in [k for k, v in _hits.items() if not v or now - v[-1] > window]:
                del _hits[stale]


def reset() -> None:
    with _lock:
        _hits.clear()
