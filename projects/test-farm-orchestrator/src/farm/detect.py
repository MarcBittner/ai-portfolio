"""Deterministic detectors: five problem classes, each tied to computed numbers."""

from __future__ import annotations

import copy

from farm.data import UTIL_FLOOR, Pool
from farm.flaky import clusters, history, unclustered_flakes
from farm.sim import simulate


def p95_without_boot(pool: Pool) -> int:
    q = copy.deepcopy(pool)
    q.cold_start_s = 0
    return simulate(q)["wait_p95_s"]


def detect(pools: list[Pool]) -> list[dict]:
    found = []
    for p in pools:
        r = simulate(p)
        if r["wait_p95_s"] > p.wait_slo_s:
            instant = p95_without_boot(p)
            if instant <= p.wait_slo_s:
                found.append({
                    "id": "cold-start-tax", "severity": "high", "pool": p.name,
                    "title": f"{p.name}: cold starts break the wait SLO",
                    "evidence": f"p95 queue wait {r['wait_p95_s']}s vs SLO {p.wait_slo_s}s; "
                                f"{r['boots']} workers booted at {p.cold_start_s}s each "
                                f"({r['boot_seconds']}s of boot time). With instant boots the "
                                f"p95 would be {instant}s, so the pool is not short of capacity."})
            else:
                found.append({
                    "id": "queue-bottleneck", "severity": "high", "pool": p.name,
                    "title": f"{p.name}: capacity bottleneck",
                    "evidence": f"p95 queue wait {r['wait_p95_s']}s vs SLO {p.wait_slo_s}s with "
                                f"all {r['workers_used']} of {p.max_workers} workers in use. "
                                f"Even with instant boots the p95 would be {instant}s."})
        if r["utilization"] < UTIL_FLOOR and p.warm_min > 1:
            found.append({
                "id": "idle-capacity", "severity": "medium", "pool": p.name,
                "title": f"{p.name}: paying for idle always-on workers",
                "evidence": f"{p.warm_min} workers always on at ${p.price_hr:.2f}/h; monthly "
                            f"slot utilization {r['utilization']:.0%} (floor "
                            f"{UTIL_FLOOR:.0%}); ${r['cost_month_usd']:,.0f} a month."})
    rows = history(pools)
    for c in clusters(rows):
        shown = f"{c['value']}" if c["dimension"] == "image" else f"{c['value']} slot density"
        rid = "flaky-image" if c["dimension"] == "image" else "flaky-density"
        found.append({
            "id": rid, "severity": "high" if c["rate"] >= 0.3 else "medium", "pool": c["pool"],
            "title": f"{c['pool']}: {len(c['tests'])} tests flake on {shown}",
            "evidence": f"{', '.join(c['tests'])} fail {c['failures']} of {c['runs']} runs "
                        f"({c['rate']:.1%}) on {shown} versus {c['rest_rate']:.1%} elsewhere.",
            "cluster": c})
    return found


def noisy_tests(pools: list[Pool]) -> list[str]:
    rows = history(pools)
    return unclustered_flakes(rows, clusters(rows))

