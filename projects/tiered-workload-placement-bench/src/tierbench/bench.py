"""Time each workload on each tier, and measure what a heavy scan does to a light query."""

from __future__ import annotations

import random
import statistics
import threading
import time
from dataclasses import dataclass

from .tiers import FEATURES, ROWS, TENANTS, Tiers

TIER_NAMES = {"sor": "system of record (row store)", "serving": "serving tier (columnar, memory)",
              "batch": "batch tier (Parquet, 1 thread)"}
FAVG = ", ".join(f"avg(f{i})" for i in range(1, FEATURES + 1))


@dataclass(frozen=True)
class Workload:
    key: str
    name: str
    shape: str
    slo_ms: float
    reps: int
    sql: str
    arg: str


WORKLOADS = [
    Workload("point", "Fetch one decision by id", "single-row lookup by key", 5, 150,
             "SELECT * FROM events WHERE id = ?", "id"),
    Workload("recent", "A customer's 50 latest decisions", "recent rows for one tenant", 25, 60,
             "SELECT id, ts, amount, decision FROM events WHERE tenant = ? "
             "ORDER BY ts DESC LIMIT 50", "tenant"),
    Workload("dashboard", "Customer dashboard: 7-day outcomes", "per-tenant aggregate over a window",
             100, 30,
             "SELECT decision, count(*), sum(amount) FROM events WHERE tenant = ? "
             "AND ts >= '2026-11-24 00:00:00' GROUP BY decision", "tenant"),
    Workload("rollup", "Portfolio rollup by country and outcome", "full-table group-by",
             400, 6,
             "SELECT country, decision, count(*), avg(score) FROM events "
             "GROUP BY country, decision", ""),
    Workload("export", "Feature export for model training", "wide scan of many columns",
             3000, 3,
             f"SELECT tenant, count(*), {FAVG} FROM events GROUP BY tenant", ""),
]
BY_KEY = {w.key: w for w in WORKLOADS}


def _arg(w: Workload, rng: random.Random) -> tuple:
    if w.arg == "id":
        return (rng.randint(1, ROWS),)
    if w.arg == "tenant":
        return (rng.randint(1, TENANTS),)
    return ()


def _time(con, w: Workload, rng: random.Random) -> float:
    args = _arg(w, rng)
    t = time.perf_counter()
    con.run(w.sql, args)
    return (time.perf_counter() - t) * 1000


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def measure(tiers: Tiers) -> dict:
    out: dict = {}
    for w in WORKLOADS:
        out[w.key] = {}
        for tier in TIER_NAMES:
            con = tiers.connect(tier)
            rng = random.Random(7)
            _time(con, w, rng)  # warm-up, not counted
            xs = [_time(con, w, rng) for _ in range(w.reps)]
            out[w.key][tier] = {"p50": round(statistics.median(xs), 2),
                                "p95": round(_pct(xs, 0.95), 2), "n": len(xs)}
    return out


def interference(tiers: Tiers, tier: str, aggressors: int = 2) -> dict:
    """p95 of the dashboard query alone, then while rollup scans loop on the same tier."""
    victim, scan = BY_KEY["dashboard"], BY_KEY["rollup"]
    reps = 40

    def run_victim() -> list[float]:
        con = tiers.connect(tier)
        rng = random.Random(11)
        _time(con, victim, rng)
        return [_time(con, victim, rng) for _ in range(reps)]

    alone = run_victim()
    stop = threading.Event()

    def hammer() -> None:
        con = tiers.connect(tier)
        while not stop.is_set():
            con.run(scan.sql)

    threads = [threading.Thread(target=hammer, daemon=True) for _ in range(aggressors)]
    for t in threads:
        t.start()
    time.sleep(0.2)
    try:
        loaded = run_victim()
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=30)
    a, b = _pct(alone, 0.95), _pct(loaded, 0.95)
    return {"alone_p95": round(a, 2), "loaded_p95": round(b, 2),
            "penalty": round(b / a, 2) if a else 0.0}


def run_all(tiers: Tiers) -> dict:
    return {"rows": ROWS, "latency": measure(tiers),
            "isolation": {t: interference(tiers, t) for t in TIER_NAMES}}
