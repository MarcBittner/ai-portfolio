"""Feature schema, point-in-time join, freshness and drift."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .data import Event, Example


@dataclass(frozen=True)
class Feature:
    name: str
    low: float
    high: float
    max_age_days: int
    owner: str


SCHEMA = (
    Feature("hops", 1, 8, 30, "terrain-graph"),
    Feature("max_cvss", 0, 10, 30, "vuln-scanner"),
    Feature("exposed_creds", 0, 10, 3, "credential-collector"),
    Feature("mfa_coverage", 0, 1, 30, "identity-sync"),
    Feature("crown_jewel", 0, 1, 30, "asset-classifier"),
    Feature("alerts", 0, 50, 7, "detection-feed"),
)
NAMES = tuple(f.name for f in SCHEMA)


def join(events: list[Event], examples: list[Example], point_in_time: bool = True):
    """One row per example. point_in_time=False takes the latest value ever seen,
    the usual mistake of joining against a current-state table."""
    by_key: dict[tuple[int, str], list[Event]] = defaultdict(list)
    for e in events:
        by_key[(e.path, e.kind)].append(e)
    for v in by_key.values():
        v.sort(key=lambda e: e.day)
    rows = []
    for ex in examples:
        values, ages = {}, {}
        for f in SCHEMA:
            seen = by_key.get((ex.path, f.name), [])
            if point_in_time:
                seen = [e for e in seen if e.day <= ex.day]
            if seen:
                values[f.name] = float(seen[-1].value)
                ages[f.name] = ex.day - seen[-1].day
        rows.append({"path": ex.path, "values": values, "ages": ages, "y": ex.exploited})
    return rows


def psi(expected: list[float], actual: list[float], bins: int = 8) -> float:
    """Population stability index over the training quantiles."""
    srt = sorted(expected)
    cuts = sorted({srt[int(len(srt) * k / bins)] for k in range(1, bins)})

    def shares(xs):
        counts = [0] * (len(cuts) + 1)
        for x in xs:
            counts[sum(x > c for c in cuts)] += 1
        return [max(c / max(len(xs), 1), 1e-4) for c in counts]

    return math.fsum((a - e) * math.log(a / e)
                     for e, a in zip(shares(expected), shares(actual), strict=True))


def monitor(reference: list[dict], batch: list[dict]) -> list[dict]:
    out = []
    n = len(batch)
    for f in SCHEMA:
        ref = [r["values"][f.name] for r in reference if f.name in r["values"]]
        cur = [r["values"][f.name] for r in batch if f.name in r["values"]]
        stale = sum(r["ages"].get(f.name, 10**6) > f.max_age_days for r in batch) / n
        bad = sum(not f.low <= x <= f.high for x in cur) / max(len(cur), 1)
        drift = psi(ref, cur) if cur else 9.9
        status = ("range" if bad > 0.01 else "stale" if stale > 0.05
                  else "drift" if drift > 0.2 else "ok")
        out.append({"feature": f.name, "owner": f.owner, "psi": round(drift, 3),
                    "out_of_range": round(bad, 3), "stale": round(stale, 3),
                    "train_mean": round(math.fsum(ref) / len(ref), 2),
                    "batch_mean": round(math.fsum(cur) / len(cur), 2) if cur else None,
                    "status": status})
    return out
