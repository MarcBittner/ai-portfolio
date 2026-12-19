"""Per-request trace: a list of spans (SQL statements, outbound calls, decisions) kept for the request log."""
from __future__ import annotations

import contextlib
import contextvars
import time
import uuid

_current: contextvars.ContextVar[Trace | None] = contextvars.ContextVar("trace", default=None)


class Trace:
    def __init__(self, method: str, path: str):
        self.id = uuid.uuid4().hex[:12]
        self.method = method
        self.path = path
        self.t0 = time.perf_counter()
        self.spans: list[dict] = []

    def offset_ms(self) -> float:
        return (time.perf_counter() - self.t0) * 1000


def start(method: str, path: str) -> Trace:
    t = Trace(method, path)
    _current.set(t)
    return t


def current() -> Trace | None:
    return _current.get()


def add(kind: str, name: str, ms: float, error: str | None = None, **attrs) -> None:
    t = _current.get()
    if t is None:
        return
    start_ms = max(t.offset_ms() - ms, 0.0)
    span = {"kind": kind, "name": name, "start_ms": round(start_ms, 2), "ms": round(ms, 2), "error": error}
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
