"""Spans, structured log lines and Prometheus counters, kept in memory."""
from __future__ import annotations

import re
import secrets
import time
from collections import Counter, deque

_DIGITS = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def scrub(value):
    """Anything shaped like a card number is masked before it can reach a log, span or response."""
    if isinstance(value, str):
        return _DIGITS.sub("[card number removed]", value)
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


class Telemetry:
    def __init__(self) -> None:
        self.counters: Counter = Counter()
        self.log: deque = deque(maxlen=200)

    def record(self, operation: str, outcome: str, started: float, **attrs) -> dict:
        span = {
            "trace_id": secrets.token_hex(16),
            "span_id": secrets.token_hex(8),
            "name": operation,
            "outcome": outcome,
            "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            "attributes": scrub(attrs),
        }
        self.counters[(operation, outcome)] += 1
        self.log.appendleft(span)
        return span

    def prometheus(self) -> str:
        lines = ["# HELP agentic_api_requests_total Requests by operation and outcome.", "# TYPE agentic_api_requests_total counter"]
        lines += [f'agentic_api_requests_total{{operation="{op}",outcome="{out}"}} {n}' for (op, out), n in sorted(self.counters.items())]
        return "\n".join(lines) + "\n"
