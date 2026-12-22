"""One hour of split traffic, generated deterministically so every run can be repeated."""

import random

from . import slo
from .services import STEPS, Service

MINUTES = 60


def _side(rng: random.Random, svc: Service, requests: int, faulty: bool) -> tuple[int, int, list[float]]:
    """Errors, slow requests and a latency sample for one minute on one side."""
    error_p, scale = svc.base_error, 1.0
    if faulty and svc.fault:
        if svc.fault.key == "subnet-egress":
            error_p = 0.48
        else:
            scale = 4.2
    sample = [svc.base_ms * scale * rng.lognormvariate(0, 0.32) for _ in range(min(requests, 120))]
    errors = sum(rng.random() < error_p for _ in range(requests))
    slow = round(requests * slo.ratio(sum(ms > svc.latency_ms for ms in sample), len(sample)))
    return errors, slow, sample


def _p95(sample: list[float]) -> int:
    ordered = sorted(sample)
    return round(ordered[int(0.95 * (len(ordered) - 1))]) if ordered else 0


def trace(svc: Service, faulty: bool) -> list[dict]:
    """One representative request served from AWS, as spans with offsets in milliseconds."""
    spans: list[tuple[str, str, int, int, bool]] = []
    at = 8

    def add(name: str, where: str, ms: int, error: bool = False) -> None:
        nonlocal at
        spans.append((name, where, at, ms, error))
        at += ms

    if svc.key == "evidence-search":
        add("search index query", "AWS", 42)
        if faulty:
            for n in range(1, 25):
                add(f"SELECT device evidence, result {n}", "on-premises", 24)
        else:
            add("SELECT device evidence, batched", "AWS", 31)
        add("render results", "AWS", 18)
    elif svc.key == "safety-alert-feed":
        add("load subscribers", "AWS", 36)
        add("send via mail relay", "on-premises", 5000 if faulty else 140, faulty)
    else:
        add("read from database", "AWS", round(svc.base_ms * 0.55))
        add("render response", "AWS", round(svc.base_ms * 0.3))
    root = (f"GET /{svc.key}", "AWS", 0, at + 6, any(s[4] for s in spans))
    keys = ("name", "where", "start_ms", "ms", "error")
    return [dict(zip(keys, s)) for s in (root, *spans)]


def run(svc: Service, weight: int, fixed: bool = False) -> dict:
    if weight not in STEPS:
        raise ValueError(f"weight must be one of {STEPS}")
    rng = random.Random(f"{svc.key}:{weight}:{fixed}")
    faulty = svc.fault is not None and not fixed
    sides: dict[str, dict] = {}
    series: dict[str, dict[str, list[int]]] = {}
    for side, share in (("onprem", 100 - weight), ("aws", weight)):
        total, errors, slow, sample = [], [], [], []
        for _ in range(MINUTES):
            n = round(svc.rpm * share / 100)
            e, s, ms = _side(rng, svc, n, faulty and side == "aws")
            total.append(n)
            errors.append(e)
            slow.append(s)
            sample.extend(ms)
        requests = sum(total)
        sides[side] = {
            "requests": requests,
            "availability": 1 - slo.ratio(sum(errors), requests) if requests else None,
            "fast_share": 1 - slo.ratio(sum(slow), requests) if requests else None,
            "p95_ms": _p95(sample),
        }
        series[side] = {"total": total, "errors": errors, "slow": slow}

    aws = series["aws"]
    checks, burns, pages = [], [], []
    for name, key, target in (("availability", "errors", svc.availability_slo), ("latency", "slow", svc.latency_slo)):
        hour = slo.window_burn(aws[key], aws["total"], target, 60)
        five = slo.window_burn(aws[key], aws["total"], target, 5)
        page = slo.first_page_minute(aws[key], aws["total"], target)
        burns.append(hour)
        pages.append(page)
        checks.append({"sli": name, "target": target, "burn_1h": round(hour, 2), "burn_5m": round(five, 2),
                       "paged_at_minute": page})

    both = series["onprem"]
    bad = sum(both["errors"]) + sum(aws["errors"])
    total = sum(both["total"]) + sum(aws["total"])
    left = slo.budget_left(svc.budget_used_before, bad, total, svc.availability_slo, svc.rpm * slo.WINDOW_MINUTES_30D)
    paged = [p for p in pages if p is not None]
    decision, reason = slo.decide(sides["aws"]["requests"], burns, bool(paged), left)
    nxt = STEPS[STEPS.index(weight) + 1] if decision == "PROCEED" and weight != STEPS[-1] else None
    return {
        "service": svc.key,
        "weight": weight,
        "fixed": fixed,
        "decision": decision,
        "reason": reason,
        "next_weight": nxt,
        "paged_at_minute": min(paged) if paged else None,
        "budget_left": round(left, 4),
        "sides": sides,
        "checks": checks,
        "errors_per_minute": aws["errors"],
        "slow_per_minute": aws["slow"],
        "requests_per_minute": aws["total"],
        "trace": trace(svc, faulty),
    }
