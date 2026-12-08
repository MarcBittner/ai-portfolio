"""Synthetic incident generator for a location-data API stack (gateway, Fargate pods, Aurora, Lambda)."""

from __future__ import annotations

import random
from typing import Any

MINUTES = 180
SIGNALS: dict[str, dict[str, Any]] = {
    "kong_5xx_pct": {"unit": "%", "label": "Gateway 5xx rate", "ns": "Custom/Gateway", "name": "Http5xxPercent"},
    "kong_p99_ms": {"unit": "ms", "label": "Gateway p99 latency", "ns": "Custom/Gateway", "name": "LatencyP99"},
    "aurora_cpu_pct": {"unit": "%", "label": "Aurora CPU", "ns": "AWS/RDS", "name": "CPUUtilization"},
    "aurora_connections": {"unit": "", "label": "Aurora connections", "ns": "AWS/RDS", "name": "DatabaseConnections"},
    "aurora_replica_lag_s": {"unit": "s", "label": "Aurora replica lag", "ns": "AWS/RDS", "name": "AuroraReplicaLag"},
    "pod_restarts_5m": {"unit": "", "label": "Pod restarts per 5 min", "ns": "ContainerInsights", "name": "pod_number_of_container_restarts"},
    "lambda_throttles": {"unit": "", "label": "Lambda throttles", "ns": "AWS/Lambda", "name": "Throttles"},
    "queue_age_s": {"unit": "s", "label": "Enrichment queue age", "ns": "AWS/SQS", "name": "ApproximateAgeOfOldestMessage"},
}
IMPACT_SIGNAL, IMPACT_LIMIT, IMPACT_FOR = "kong_p99_ms", 1500.0, 3

EXISTING_RULES = [
    {"id": "gw-5xx", "metric": "kong_5xx_pct", "threshold": 2.0, "for_min": 5},
    {"id": "db-cpu", "metric": "aurora_cpu_pct", "threshold": 85.0, "for_min": 10},
    {"id": "db-replica-lag", "metric": "aurora_replica_lag_s", "threshold": 120.0, "for_min": 5},
]

KINDS: dict[str, dict[str, Any]] = {
    "conn-exhaustion": {
        "title": "Post-migration connection pool exhaustion",
        "story": "After the database migration the pods keep more connections open each hour. Gateway retries hide the errors, so the 5xx alarm stays quiet while latency climbs.",
        "cause": "aurora_connections", "ticket_delay": 31,
        "effects": {"aurora_connections": (55, 45, 360), "aurora_cpu_pct": (60, 50, 30),
                    "kong_p99_ms": (88, 25, 2800), "kong_5xx_pct": (120, 30, 1.3)},
    },
    "replica-lag": {
        "title": "Replica lag serving stale reads",
        "story": "A long batch job on the writer pushes replica lag up. Reads time out slowly; the lag alarm exists but its threshold is above anything the replica reached.",
        "cause": "aurora_replica_lag_s", "ticket_delay": 27,
        "effects": {"aurora_replica_lag_s": (70, 40, 95), "kong_p99_ms": (96, 30, 2400),
                    "kong_5xx_pct": (125, 30, 1.2)},
    },
    "restart-loop": {
        "title": "Pod restart loop hidden by retries",
        "story": "A memory leak makes pods restart every few minutes. Retries and the other replicas absorb it, so error rate and CPU look normal until capacity runs out.",
        "cause": "pod_restarts_5m", "ticket_delay": 34,
        "effects": {"pod_restarts_5m": (60, 30, 9), "kong_p99_ms": (100, 25, 2300),
                    "kong_5xx_pct": (118, 30, 1.0)},
    },
    "lambda-throttle": {
        "title": "Enrichment Lambda throttled, queue backing up",
        "story": "A new batch caller uses up the account concurrency. Enrichment falls behind, results go stale, and nothing alarms on throttles or queue age.",
        "cause": "lambda_throttles", "ticket_delay": 29,
        "effects": {"lambda_throttles": (65, 30, 140), "queue_age_s": (70, 60, 900),
                    "kong_p99_ms": (105, 25, 2100)},
    },
}
DEFAULT = "conn-exhaustion"


def _ramp(t: int, t0: float, dur: float) -> float:
    return min(1.0, max(0.0, (t - t0) / dur))


def _base(rng: random.Random) -> dict[str, list[float]]:
    def g(mu: float, sd: float, floor: float = 0.0) -> list[float]:
        return [max(floor, rng.gauss(mu, sd)) for _ in range(MINUTES)]

    def count(p: float) -> list[float]:
        return [1.0 if rng.random() < p else 0.0 for _ in range(MINUTES)]

    return {"kong_5xx_pct": g(0.3, 0.08), "kong_p99_ms": g(220, 25), "aurora_cpu_pct": g(38, 4),
            "aurora_connections": g(120, 6), "aurora_replica_lag_s": g(0.3, 0.1),
            "pod_restarts_5m": count(0.04), "lambda_throttles": count(0.03), "queue_age_s": g(4, 1.5)}


def series(kind: str | None, seed: int) -> dict[str, list[float]]:
    rng = random.Random(f"{kind}:{seed}")
    out = _base(rng)
    if kind is None:
        return {k: [round(x, 2) for x in v] for k, v in out.items()}
    shift = rng.randint(-6, 6) if seed != 1 else 0
    scale = 1.0 if seed == 1 else rng.uniform(0.85, 1.15)
    for sig, (t0, dur, peak) in KINDS[kind]["effects"].items():
        for t in range(MINUTES):
            add = peak * scale * _ramp(t, t0 + shift, dur)
            if sig == "pod_restarts_5m" or sig == "lambda_throttles":
                add = round(add)
            out[sig][t] += add
    return {k: [round(x, 2) for x in v] for k, v in out.items()}


def impact_start(values: list[float]) -> int | None:
    run = 0
    for t, v in enumerate(values):
        run = run + 1 if v > IMPACT_LIMIT else 0
        if run >= IMPACT_FOR:
            return t - IMPACT_FOR + 1
    return None


def build(kind: str, seed: int = 1) -> dict[str, Any]:
    meta = KINDS[kind]
    s = series(kind, seed)
    imp = impact_start(s[IMPACT_SIGNAL])
    return {"id": kind, "seed": seed, "title": meta["title"], "story": meta["story"], "cause": meta["cause"],
            "minutes": MINUTES, "signals": SIGNALS, "series": s, "quiet": series(None, seed + 1000),
            "rules": [dict(r) for r in EXISTING_RULES], "impact_start": imp,
            "ticket_min": None if imp is None else imp + meta["ticket_delay"]}


def listing() -> list[dict[str, str]]:
    return [{"id": k, "title": v["title"], "story": v["story"]} for k, v in KINDS.items()]
