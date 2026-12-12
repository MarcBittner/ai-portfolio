"""Deterministic analysis: every number and every root-cause group comes from here, never from the model."""

import math
from collections import defaultdict
from statistics import median

from buildops.farm import BASE_WAIT_MAX, FETCH_MIN, Farm

SLO_WAIT_MIN = 15
SLO_TARGET = 0.95
MIN_HITS = 5
MIN_RATE = 0.6
ATTRS = ["pool", "package", "builder"]
ORDER = ["LOW_CACHE_HIT", "QUEUE_SATURATION", "DISK_FULL_WORKSPACE", "LNK2019_UNRESOLVED_EXTERNAL", "AGENT_DISCONNECT"]


def _p95(xs: list[int]) -> int:
    xs = sorted(xs)
    return xs[max(0, math.ceil(0.95 * len(xs)) - 1)] if xs else 0


def metrics(farm: Farm, fixes: list[tuple[dict, list[str]]] | None = None) -> dict:
    """`fixes`: (finding, builder scope) pairs a simulated change removes; fixed builds are assumed healthy."""
    fixed = {i: f["error"] for f, scope in fixes or [] for i in f["_ids"]
             if farm.builds[int(i[1:])].builder in scope}
    waits, ok, hits, lost, rebuilt = [], 0, 0, 0, 0
    for b in farm.builds:
        err, hit, wait, mins = b.error, b.hit, b.wait, b.minutes
        k = fixed.get(b.id)
        if k == "LOW_CACHE_HIT":
            hit, mins = True, FETCH_MIN
        elif k == "QUEUE_SATURATION":
            wait = min(wait, BASE_WAIT_MAX)
        elif k:
            err, hit, mins = None, True, FETCH_MIN
        waits.append(wait)
        if err:
            lost += mins
            continue
        ok += 1
        hits += hit
        rebuilt += 0 if hit else mins - FETCH_MIN
    n = len(farm.builds)
    within = sum(w <= SLO_WAIT_MIN for w in waits)
    return {"builds": n, "builders": len(farm.builders), "success_pct": round(100 * ok / n, 1),
            "failed_builds": n - ok, "cache_hit_pct": round(100 * hits / n, 1), "p95_wait_min": _p95(waits),
            "within_wait_pct": round(100 * within / n, 1),
            "slo": f"{int(SLO_TARGET * 100)}% of builds start within {SLO_WAIT_MIN} min of being queued",
            "slo_met": within / n >= SLO_TARGET, "failed_minutes": lost, "rebuilt_minutes": rebuilt}


def pools(farm: Farm) -> list[dict]:
    out = []
    for pool in sorted({p for p in farm.builders.values()}):
        bs = [b for b in farm.builds if b.pool == pool]
        ok = [b for b in bs if not b.error]
        out.append({"pool": pool, "builders": len(farm.pool_builders(pool)), "builds": len(bs),
                    "failed": len(bs) - len(ok), "cache_hit_pct": round(100 * sum(b.hit for b in ok) / len(ok), 1)
                    if ok else 0.0, "p95_wait_min": _p95([b.wait for b in bs])})
    return out


def _failure_findings(farm: Farm) -> list[dict]:
    index: dict[str, dict[str, list]] = {a: defaultdict(list) for a in ATTRS}
    for b in farm.builds:
        for a in ATTRS:
            index[a][getattr(b, a)].append(b)
    out = []
    for err in sorted({b.error for b in farm.builds if b.error}):
        left = [b for b in farm.builds if b.error == err]
        while left:
            best = None
            for a in ATTRS:
                for val, grp in sorted(index[a].items()):
                    hit = [b for b in left if getattr(b, a) == val]
                    rate = len(hit) / len(grp)
                    if len(hit) >= MIN_HITS and rate >= MIN_RATE and (
                            best is None or (len(hit), rate) > (len(best[2]), best[3])):
                        best = (a, val, hit, rate, len(grp))
            if not best:
                break
            a, val, hit, rate, exposed = best
            scope = (farm.pool_builders(val) if a == "pool" else [val] if a == "builder"
                     else sorted({b.builder for b in hit}))
            out.append({"error": err, "attr": a, "value": val, "builders": scope, "builds": len(hit),
                        "exposed": exposed, "rate": round(rate, 3), "wasted_minutes": sum(b.minutes for b in hit),
                        "_ids": [b.id for b in hit]})
            ids = {b.id for b in hit}
            left = [b for b in left if b.id not in ids]
    return out


def _other(farm: Farm, pool: str, fn) -> float:
    return median(fn(p) for p in sorted(set(farm.builders.values())) if p != pool)


def _cache_findings(farm: Farm) -> list[dict]:
    def stats(pool):
        ok = [b for b in farm.builds if b.pool == pool and not b.error]
        return ok, (sum(b.hit for b in ok) / len(ok) if ok else 1.0)

    out = []
    for pool in sorted(set(farm.builders.values())):
        ok, rate = stats(pool)
        base = _other(farm, pool, lambda p: stats(p)[1])
        if len(ok) < 20 or rate >= 0.5 or base - rate < 0.3:
            continue
        misses = [b for b in ok if not b.hit]
        excess = misses[: max(0, len(misses) - round((1 - base) * len(ok)))]
        out.append({"error": "LOW_CACHE_HIT", "attr": "pool", "value": pool, "builders": farm.pool_builders(pool),
                    "builds": len(excess), "exposed": len(ok), "rate": round(rate, 3),
                    "wasted_minutes": sum(b.minutes - FETCH_MIN for b in excess),
                    "hit_pct": round(100 * rate), "baseline_pct": round(100 * base),
                    "_ids": [b.id for b in excess]})
    return out


def _queue_findings(farm: Farm) -> list[dict]:
    def p95(pool):
        return _p95([b.wait for b in farm.builds if b.pool == pool])

    out = []
    for pool in sorted(set(farm.builders.values())):
        mine, base = p95(pool), _other(farm, pool, p95)
        if mine <= SLO_WAIT_MIN or mine < 2 * base:
            continue
        slow = [b for b in farm.builds if b.pool == pool and b.wait > SLO_WAIT_MIN]
        total = sum(b.pool == pool for b in farm.builds)
        out.append({"error": "QUEUE_SATURATION", "attr": "pool", "value": pool, "builders": farm.pool_builders(pool),
                    "builds": len(slow), "exposed": total, "rate": round(len(slow) / total, 3),
                    "wasted_minutes": sum(b.wait - SLO_WAIT_MIN for b in slow), "p95_wait": mine,
                    "baseline_p95": round(base), "_ids": [b.id for b in slow]})
    return out


def findings(farm: Farm) -> list[dict]:
    fs = _failure_findings(farm) + _cache_findings(farm) + _queue_findings(farm)
    fs.sort(key=lambda f: (ORDER.index(f["error"]) if f["error"] in ORDER else 99, f["value"]))
    for f in fs:
        f["id"] = f"{f['error']}:{f['attr']}={f['value']}".lower()
    return fs


def transient(farm: Farm, fs: list[dict]) -> int:
    explained = {i for f in fs for i in f["_ids"]}
    return sum(1 for b in farm.builds if b.error and b.id not in explained)
