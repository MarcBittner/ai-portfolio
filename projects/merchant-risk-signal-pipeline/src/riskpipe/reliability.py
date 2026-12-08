"""Retry, timeout and circuit-breaker policy over simulated vendors.

Vendor latency and failures are simulated on a virtual clock so traces are reproducible; the policy code is real.
"""

from __future__ import annotations

from dataclasses import dataclass, field

ATTEMPT_TIMEOUT_MS = 4000
MAX_ATTEMPTS = 3
BACKOFF_MS = 250
BREAKER_THRESHOLD = 4
CRITICAL = {"sanctions", "registry"}

BASE_LATENCY = {"web_fetch": 900, "domain": 250, "registry": 380, "sanctions": 220, "reputation": 300}


def plan(source: str, scenario: str) -> list[tuple]:
    """Outcome sequence for successive attempts; the last entry repeats."""
    base = BASE_LATENCY[source]
    if source == "registry" and scenario == "registry_slow":
        return [("ok", 9000), ("ok", base)]
    if source == "registry" and scenario == "registry_down":
        return [("http_500", 120)]
    if source == "reputation" and scenario == "reputation_ratelimited":
        return [("http_429", 90, 1000), ("ok", base)]
    if source == "sanctions" and scenario == "sanctions_down":
        return [("http_500", 100)]
    return [("ok", base)]


@dataclass
class Breaker:
    failures: dict[str, int] = field(default_factory=dict)

    def is_open(self, source: str) -> bool:
        return self.failures.get(source, 0) >= BREAKER_THRESHOLD

    def record(self, source: str, ok: bool) -> None:
        self.failures[source] = 0 if ok else self.failures.get(source, 0) + 1


def call(source: str, scenario: str, start_ms: int, breaker: Breaker) -> dict:
    """Run one source under the policy. Returns the outcome and every attempt, for the trace."""
    out = {"source": source, "start_ms": start_ms, "attempts": [], "ok": False, "end_ms": start_ms, "breaker": "closed", "error": ""}
    if breaker.is_open(source):
        out.update(breaker="open", error="circuit breaker open, call skipped")
        return out
    seq = plan(source, scenario)
    t = start_ms
    for n in range(MAX_ATTEMPTS):
        step = seq[min(n, len(seq) - 1)]
        kind, latency = step[0], step[1]
        if latency > ATTEMPT_TIMEOUT_MS:
            kind, latency = "timeout", ATTEMPT_TIMEOUT_MS
        att = {"n": n + 1, "result": kind, "ms": latency, "wait_ms": 0}
        t += latency
        breaker.record(source, kind == "ok")
        out["attempts"].append(att)
        if kind == "ok":
            out["ok"] = True
            break
        if n < MAX_ATTEMPTS - 1:
            wait = step[2] if kind == "http_429" else BACKOFF_MS * 2**n
            att["wait_ms"] = wait
            t += wait
        if breaker.is_open(source):
            out["breaker"] = "opened"
            out["error"] = f"breaker opened after {BREAKER_THRESHOLD} consecutive failures"
            break
    out["end_ms"] = t
    if not out["ok"] and not out["error"]:
        out["error"] = f"gave up after {len(out['attempts'])} attempts ({out['attempts'][-1]['result']})"
    return out
