"""OpenTelemetry-shaped spans: ids, parent, kind, duration and attributes."""

import time
from contextlib import contextmanager

PRICE_PER_MTOK = {"small": (0.25, 1.25), "large": (3.0, 15.0)}


def est_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def cost_usd(tier: str, tok_in: int, tok_out: int) -> float:
    pin, pout = PRICE_PER_MTOK[tier]
    return (tok_in * pin + tok_out * pout) / 1_000_000


class Trace:
    def __init__(self, trace_id: str) -> None:
        self.trace_id = trace_id
        self.spans: list[dict] = []
        self._t0 = time.perf_counter()
        self._stack: list[str] = []

    @contextmanager
    def span(self, name: str, kind: str, **attrs):
        sid = f"{len(self.spans) + 1:04x}"
        rec = {"span_id": sid, "parent": self._stack[-1] if self._stack else None,
               "name": name, "kind": kind,
               "start_ms": round((time.perf_counter() - self._t0) * 1000, 2),
               "attrs": dict(attrs)}
        self.spans.append(rec)
        self._stack.append(sid)
        t = time.perf_counter()
        try:
            yield rec["attrs"]
        finally:
            rec["dur_ms"] = round((time.perf_counter() - t) * 1000, 2)
            self._stack.pop()

    def total_cost(self) -> float:
        return round(sum(s["attrs"].get("cost_usd", 0.0) for s in self.spans), 6)

    def otlp(self) -> dict:
        return {"resourceSpans": [{"resource": {"attributes": [
            {"key": "service.name", "value": {"stringValue": "agent-integration-sandbox"}}]},
            "scopeSpans": [{"spans": [{
                "traceId": self.trace_id, "spanId": s["span_id"],
                "parentSpanId": s["parent"] or "", "name": s["name"],
                "startTimeUnixNano": int(s["start_ms"] * 1e6),
                "endTimeUnixNano": int((s["start_ms"] + s.get("dur_ms", 0)) * 1e6),
                "attributes": [{"key": k, "value": {"stringValue": str(v)}}
                               for k, v in {"span.kind": s["kind"], **s["attrs"]}.items()],
            } for s in self.spans]}]}]}
