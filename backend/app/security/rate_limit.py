"""In-memory sliding-window rate limiter for API and voice endpoints."""

import time
from collections import defaultdict, deque
from threading import Lock

from app.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by actor/IP."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int | None = None, window_seconds: int | None = None) -> tuple[bool, int]:
        """Return (allowed, remaining_requests)."""
        settings = get_settings()
        max_req = limit if limit is not None else settings.rate_limit_requests
        window = window_seconds if window_seconds is not None else settings.rate_limit_window_seconds
        now = time.monotonic()
        cutoff = now - window

        with self._lock:
            dq = self._buckets[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= max_req:
                return False, 0
            dq.append(now)
            return True, max(0, max_req - len(dq))

    def reset(self) -> None:
        """Clear all counters (useful in automated tests)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()
