"""User-isolated short-TTL read cache preventing cross-user data leakage."""

import time
from threading import Lock
from typing import Any, Callable, Tuple


class ScopedTTLCache:
    """Thread-safe TTL cache strictly keyed by (namespace, employee_id, role, extra)."""

    def __init__(self) -> None:
        self._store: dict[Tuple[str, str, str, str], tuple[float, Any]] = {}
        self._lock = Lock()

    def get_or_compute(
        self,
        namespace: str,
        employee_id: str,
        role: str,
        extra: str,
        ttl_seconds: float,
        compute_fn: Callable[[], Any],
    ) -> Any:
        key = (namespace, employee_id.upper(), role.lower(), extra)
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry and entry[0] > now:
                return entry[1]

        value = compute_fn()
        with self._lock:
            self._store[key] = (time.monotonic() + ttl_seconds, value)
        return value

    def invalidate_namespaces(self, *namespaces: str) -> None:
        targets = set(namespaces)
        with self._lock:
            keys_to_del = [k for k in self._store if k[0] in targets]
            for k in keys_to_del:
                del self._store[k]

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


api_cache = ScopedTTLCache()
