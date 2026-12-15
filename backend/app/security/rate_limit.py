"""Persistent PostgreSQL-backed sliding-window rate limiter with fast in-memory fallback."""

import time
from collections import defaultdict, deque
from threading import Lock

from app.config import get_settings
from app.db.connection import db_session


class PersistentRateLimiter:
    """Rate limiter backed by PostgreSQL rate_limit_entries with in-memory fallback."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(
        self,
        key: str,
        limit: int | None = None,
        window_seconds: int | None = None,
        use_db: bool = True,
    ) -> tuple[bool, int]:
        settings = get_settings()
        max_req = limit if limit is not None else settings.rate_limit_requests
        window = window_seconds if window_seconds is not None else settings.rate_limit_window_seconds

        if use_db:
            try:
                with db_session(register_vec=False) as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO rate_limit_entries (rate_key, window_start, request_count)
                            VALUES (%s, NOW(), 1)
                            ON CONFLICT (rate_key) DO UPDATE SET
                                request_count = CASE
                                    WHEN rate_limit_entries.window_start <= NOW() - (%s * INTERVAL '1 second')
                                    THEN 1
                                    ELSE rate_limit_entries.request_count + 1
                                END,
                                window_start = CASE
                                    WHEN rate_limit_entries.window_start <= NOW() - (%s * INTERVAL '1 second')
                                    THEN NOW()
                                    ELSE rate_limit_entries.window_start
                                END
                            RETURNING request_count
                            """,
                            (key[:160], window, window),
                        )
                        row = cur.fetchone()
                        cnt = int(row["request_count"]) if row else 1
                        if cnt > max_req:
                            return False, 0
                        return True, max(0, max_req - cnt)
            except Exception:
                # Fall back to in-memory limiter if DB is unavailable (e.g. unit tests)
                pass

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
        with self._lock:
            self._buckets.clear()
        try:
            with db_session(register_vec=False) as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM rate_limit_entries")
        except Exception:
            pass


rate_limiter = PersistentRateLimiter()
