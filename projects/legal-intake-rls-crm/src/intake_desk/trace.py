"""Per-request trace: spans for SQL statements, model calls and agent steps, kept in a ring buffer."""
from __future__ import annotations

import collections
import contextlib
import contextvars
import threading
import time
import uuid

_current: contextvars.ContextVar[Trace | None] = contextvars.ContextVar("trace", default=None)
_lock = threading.Lock()
RING: collections.deque[Trace] = collections.deque(maxlen=300)


class Trace:
    def __init__(self, method: str, path: str, user: str | None = None):
        self.id = uuid.uuid4().hex[:10]
        self.method = method
        self.path = path
        self.user = user
        self.t0 = time.perf_counter()
        self.at = time.time()
        self.status = 0
        self.total_ms = 0.0
        self.spans: list[dict] = []

    def offset_ms(self) -> float:
        return (time.perf_counter() - self.t0) * 1000

    def summary(self) -> dict:
        n_sql = sum(1 for s in self.spans if s["kind"] == "sql")
        err = sum(1 for s in self.spans if s.get("error"))
        return {"id": self.id, "method": self.method, "path": self.path, "user": self.user, "status": self.status,
                "ms": round(self.total_ms, 1), "sql": n_sql, "errors": err, "at": self.at}

    def full(self) -> dict:
        return {**self.summary(), "spans": self.spans}


def start(method: str, path: str, user: str | None = None) -> Trace:
    t = Trace(method, path, user)
    _current.set(t)
    return t


def finish(t: Trace, status: int) -> None:
    t.status = status
    t.total_ms = t.offset_ms()
    if t.path.startswith("/api/traces") or t.path in ("/health", "/api/users"):
        return
    with _lock:
        RING.append(t)


def current() -> Trace | None:
    return _current.get()


def add(kind: str, name: str, ms: float, error: str | None = None, **attrs) -> None:
    t = _current.get()
    if t is None:
        return
    span = {"kind": kind, "name": name, "start_ms": round(max(t.offset_ms() - ms, 0.0), 2),
            "ms": round(ms, 2), "error": error}
    if attrs:
        span["attrs"] = attrs
    t.spans.append(span)


@contextlib.contextmanager
def span(kind: str, name: str, **attrs):
    t0 = time.perf_counter()
    err = None
    try:
        yield
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
        raise
    finally:
        add(kind, name, (time.perf_counter() - t0) * 1000, error=err, **attrs)


def recent(n: int = 60) -> list[dict]:
    with _lock:
        items = list(RING)[-n:]
    return [t.summary() for t in reversed(items)]


def get(tid: str) -> dict | None:
    with _lock:
        for t in RING:
            if t.id == tid:
                return t.full()
    return None


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    v = sorted(values)
    k = min(len(v) - 1, max(0, round(p / 100 * (len(v) - 1))))
    return v[k]
