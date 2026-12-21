from __future__ import annotations

import threading
import time
from typing import Any


class TTLCache:
    """Small in-process TTL cache with hit/miss counters and an injectable clock."""

    def __init__(self, ttl: float = 30.0, max_entries: int = 512, clock=time.monotonic) -> None:
        self.ttl = ttl
        self.max_entries = max_entries
        self._clock = clock
        self._lock = threading.Lock()
        self._data: dict[str, tuple[float, Any]] = {}
        self._hits = 0
        self._misses = 0
        self._sets = 0
        self._evictions = 0

    def get(self, key: str) -> Any:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                self._misses += 1
                return None
            expires, value = item
            if expires <= self._clock():
                del self._data[key]
                self._misses += 1
                return None
            self._hits += 1
            return value

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            now = self._clock()
            if key not in self._data and len(self._data) >= self.max_entries:
                self._evict_locked(now, force=True)
            self._data[key] = (now + self.ttl, value)
            self._sets += 1

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def clear_prefix(self, prefix: str) -> int:
        with self._lock:
            keys = [k for k in self._data if k.startswith(prefix)]
            for k in keys:
                del self._data[k]
            return len(keys)

    def _evict_locked(self, now: float, force: bool = False) -> None:
        expired = [k for k, (expires, _) in self._data.items() if expires <= now]
        for k in expired:
            del self._data[k]
            self._evictions += 1
        if force and len(self._data) >= self.max_entries:
            oldest = min(self._data, key=lambda k: self._data[k][0])
            del self._data[oldest]
            self._evictions += 1

    def stats(self) -> dict[str, float | int]:
        with self._lock:
            total = self._hits + self._misses
            return {
                "entries": len(self._data),
                "max_entries": self.max_entries,
                "ttl_seconds": self.ttl,
                "hits": self._hits,
                "misses": self._misses,
                "sets": self._sets,
                "evictions": self._evictions,
                "hit_ratio": round(self._hits / total, 4) if total else 0.0,
            }
