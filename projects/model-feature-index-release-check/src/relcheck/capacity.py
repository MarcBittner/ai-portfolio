"""Autoscaling estimate: an M/M/c queue per request, with an answer cache in front."""

import math

GENERATE_MS = 220.0
CACHE_MS = 6.0
SLOTS = 4
REPLICA_USD_MONTH = 730 * 1.20


def _wait_p95_ms(rate: float, service_ms: float, servers: int) -> float:
    mu = 1000.0 / service_ms
    load = rate / mu
    if load >= servers:
        return math.inf
    term, total = 1.0, 1.0
    for n in range(1, servers):
        term *= load / n
        total += term
    last = term * load / servers * servers / (servers - load)
    wait_prob = last / (total + last)
    if wait_prob <= 0.05:
        return 0.0
    return 1000.0 * math.log(wait_prob / 0.05) / (servers * mu - rate)


def plan(peak_rps: int, cache_hit: float, max_replicas: int, scanned: int, limit_ms: int = 450) -> dict:
    service = 8.0 + 0.05 * scanned + GENERATE_MS
    rate = peak_rps * (1 - cache_hit)
    best = None
    for n in range(1, max_replicas + 1):
        p95 = service + _wait_p95_ms(rate, service, n * SLOTS)
        best = (n, p95)
        if p95 <= limit_ms:
            break
    n, p95 = best
    return {
        "replicas": n,
        "p95_ms": None if math.isinf(p95) else round(p95),
        "ok": p95 <= limit_ms,
        "limit_ms": limit_ms,
        "usd_month": round(n * REPLICA_USD_MONTH),
        "cached_ms": CACHE_MS,
    }
