"""Tracing and metrics in the shape an OpenTelemetry exporter would receive: a span list per
request and a small rolling summary with alert rules."""
from __future__ import annotations

import math
import time
from contextlib import contextmanager


class Trace:
    """Collects spans with duration and start offset for one operation."""

    def __init__(self) -> None:
        self._t0 = time.perf_counter()
        self.spans: list[dict] = []

    @contextmanager
    def span(self, name: str, **attrs):
        start = time.perf_counter()
        rec: dict = {"name": name, "status": "ok", "attrs": attrs}
        try:
            yield rec
        except Exception:
            rec["status"] = "error"
            raise
        finally:
            rec["dur_ms"] = round((time.perf_counter() - start) * 1000, 1)
            rec["at_ms"] = round((start - self._t0) * 1000, 1)
            self.spans.append(rec)


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return round(ordered[rank - 1], 1)


class Metrics:
    """Rolling request metrics for the synchronous letter engine and its alert rules."""

    def __init__(self, keep: int = 200) -> None:
        self.keep = keep
        self.requests: list[dict] = []

    def record(self, *, path: str, latency_ms: float, guardrail_rejected: bool, status: str = "ok",
               tier: str = "") -> None:
        self.requests.append({"path": path, "latency_ms": round(latency_ms, 1), "guardrail_rejected": guardrail_rejected,
                              "status": status, "tier": tier})
        if len(self.requests) > self.keep:
            self.requests = self.requests[-self.keep:]

    def summary(self, *, deadline_ms: int, max_fallback_rate: float, max_guardrail_rejects: int,
                slo_ok: int = 0) -> dict:
        rs = self.requests
        n = len(rs)
        ok_lat = [r["latency_ms"] for r in rs if r["status"] == "ok"]
        model = sum(1 for r in rs if r["path"] == "model")
        guardrail_rejects = sum(1 for r in rs if r["guardrail_rejected"])
        errors = sum(1 for r in rs if r["status"] != "ok")
        template_count = n - model
        template_rate = round(template_count / n, 3) if n else 0.0
        p50 = percentile(ok_lat, 50)
        p95 = percentile(ok_lat, 95)
        alerts: list[str] = []
        if n >= 4 and template_rate > max_fallback_rate:
            alerts.append(f"deterministic-path rate {template_rate:.0%} is above the {max_fallback_rate:.0%} SLO")
        if ok_lat and p95 > deadline_ms:
            alerts.append(f"p95 latency {p95:.0f} ms is above the {deadline_ms} ms deadline")
        if guardrail_rejects > max_guardrail_rejects:
            alerts.append(f"{guardrail_rejects} model output(s) rejected by the guardrail (limit {max_guardrail_rejects})")
        if errors:
            alerts.append(f"{errors} request(s) ended in error")
        return {
            "requests": n,
            "model_answers": model,
            "deterministic_answers": template_count,
            "template_rate": template_rate,
            "guardrail_rejects": guardrail_rejects,
            "errors": errors,
            "p50_ms": p50,
            "p95_ms": p95,
            "deadline_ms": deadline_ms,
            "alerts": alerts,
            "recent": rs[-10:],
            "slo_ok": slo_ok,
        }
