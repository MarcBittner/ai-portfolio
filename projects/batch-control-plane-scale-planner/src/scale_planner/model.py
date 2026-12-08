"""Capacity model of a job control plane. Every constant is a stated assumption, not a benchmark."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import product

JOBS_PER_DAY = 100_000_000
PEAK_FACTOR = 3.0
HEADROOM = 0.70
SATURATED = 0.85
HORIZON_MONTHS = 24
SANDBOX_SHARE = 0.08

PG_WRITES = 25_000  # row writes/s on one primary
PG_CLAIMS = 8_000  # SKIP LOCKED claims/s on one primary
PG_STORAGE_TB = 24.0
PG_CONNECTIONS = 5_000
REDIS_CLAIMS = 100_000
SCHEDULER_RATE = 6_000  # jobs/s expanded by one leader
SHARD_EFFICIENCY = 0.85
SCHED_EFFICIENCY = 0.90
FIXED_PODS = 250
MAX_PODS = 3_500
JOBS_PER_POD = 20.0
CONNS_PER_POD = 10
ROW_KB = 2.0

SHARDS = (1, 2, 4, 8, 16)
SCHEDULERS = (1, 2, 4, 8, 16)


@dataclass(frozen=True)
class Lever:
    id: str
    name: str
    eng_weeks: float
    usd_month: int
    needs: tuple[str, ...] = ()
    why_needed: str = ""


LEVERS: dict[str, Lever] = {
    x.id: x
    for x in (
        Lever("idempotency_keys", "Idempotency keys on every job", 6, 0),
        Lever("shard_key", "Shard key (loan id) and backfill", 8, 0),
        Lever("cdc_outbox", "Outbox and change capture", 5, 900),
        Lever("connection_pooler", "Database connection pooler", 2, 600),
        Lever("batch_claim", "Claim jobs in batches", 3, 0),
        Lever(
            "redis_dispatch", "Dispatch queue in Redis", 8, 6_000, ("idempotency_keys",),
            "A Redis failover can replay a claimed job, so a payment could post twice.",
        ),
        Lever(
            "clickhouse_history", "Job history in ClickHouse", 9, 9_000, ("cdc_outbox",),
            "Writing history to two stores without an outbox can lose audit rows.",
        ),
        Lever(
            "vitess_shards", "Shard the job database with Vitess", 14, 0, ("shard_key",),
            "Sharding without a chosen and backfilled key leaves cross-shard job transactions.",
        ),
        Lever("scheduler_partitions", "Partition the scheduler", 7, 0),
        Lever(
            "worker_autoscale", "Autoscale workers on queue depth", 3, 0, ("connection_pooler",),
            "Thousands of new pods would exhaust database connections.",
        ),
        Lever("sandbox_isolation", "Separate production-like sandbox", 6, 7_000),
    )
}


@dataclass(frozen=True)
class Plan:
    levers: frozenset[str] = field(default_factory=frozenset)
    shards: int = 1
    schedulers: int = 1

    @staticmethod
    def of(ids: list[str] | set[str], shards: int = 8, schedulers: int = 8) -> Plan:
        ids = frozenset(i for i in ids if i in LEVERS)
        return Plan(
            ids,
            shards if "vitess_shards" in ids else 1,
            schedulers if "scheduler_partitions" in ids else 1,
        )


def component_util(plan: Plan, growth: float) -> list[dict]:
    on = plan.levers.__contains__
    share = 1.0 if on("sandbox_isolation") else 1.0 + SANDBOX_SHARE
    per_day = JOBS_PER_DAY * growth * share
    peak = per_day / 86_400 * PEAK_FACTOR
    shard_factor = 1.0 if plan.shards == 1 else plan.shards * SHARD_EFFICIENCY

    # insert + claim + complete + history row
    writes = 4.0
    if on("redis_dispatch"):
        writes -= 1.0
    elif on("batch_claim"):
        writes -= 0.8
    if on("clickhouse_history"):
        writes -= 1.0

    retention_days = 3 if on("clickhouse_history") else 90
    storage = per_day * ROW_KB * retention_days / 1e9

    if on("redis_dispatch"):
        claim_cap = REDIS_CLAIMS
    else:
        claim_cap = PG_CLAIMS * shard_factor * (2.0 if on("batch_claim") else 1.0)

    sched_cap = SCHEDULER_RATE * (
        1.0 if plan.schedulers == 1 else plan.schedulers * SCHED_EFFICIENCY
    )
    pods_cap = MAX_PODS if on("worker_autoscale") else FIXED_PODS
    pods_used = min(peak / JOBS_PER_POD / HEADROOM, pods_cap)
    conns = pods_used * CONNS_PER_POD * (0.1 if on("connection_pooler") else 1.0)

    rows = [
        ("db_writes", "Job database writes", writes * peak, PG_WRITES * shard_factor, "writes/s"),
        ("claims", "Job claim rate", peak, claim_cap, "claims/s"),
        ("scheduler", "Scheduler (creates and fans out work)", peak, sched_cap, "jobs/s"),
        ("workers", "Worker fleet", peak, pods_cap * JOBS_PER_POD, "jobs/s"),
        ("storage", "Job database storage", storage, PG_STORAGE_TB * plan.shards, "TB"),
        ("connections", "Database connections", conns, PG_CONNECTIONS * plan.shards, "connections"),
    ]
    return [
        {
            "id": i, "name": n, "demand": round(d), "capacity": round(c), "unit": u,
            "util": round(d / c, 3),
        }
        for i, n, d, c, u in rows
    ]


def over(plan: Plan, growth: float, limit: float = HEADROOM) -> list[str]:
    return [c["id"] for c in component_util(plan, growth) if c["util"] > limit]


def gate(plan: Plan) -> list[dict]:
    return [
        {"lever": i, "needs": n, "why": LEVERS[i].why_needed}
        for i in LEVERS
        if i in plan.levers
        for n in LEVERS[i].needs
        if n not in plan.levers
    ]


def usd_month(plan: Plan, growth: float) -> int:
    fixed = sum(LEVERS[i].usd_month for i in plan.levers)
    db = 4_500 * plan.shards
    sched = 400 * plan.schedulers
    peak = JOBS_PER_DAY * growth / 86_400 * PEAK_FACTOR
    if "worker_autoscale" in plan.levers:
        pods = min(peak / PEAK_FACTOR / JOBS_PER_POD / HEADROOM * 1.4, MAX_PODS)
    else:
        pods = FIXED_PODS
    return int(fixed + db + sched + math.ceil(pods) * 90)


def eng_weeks(ids: frozenset[str] | set[str]) -> float:
    return sum(LEVERS[i].eng_weeks for i in ids)


def best_plan(growth: float) -> Plan | None:
    """Cheapest safe plan in engineer time plus run cost that keeps every component under HEADROOM."""
    ids = [i for i in LEVERS if i not in ("vitess_shards", "scheduler_partitions")]
    best: tuple[float, Plan] | None = None
    for mask in range(1 << len(ids)):
        chosen = {ids[k] for k in range(len(ids)) if mask >> k & 1}
        for shards, sched in product(SHARDS, SCHEDULERS):
            full = set(chosen)
            if shards > 1:
                full.add("vitess_shards")
            if sched > 1:
                full.add("scheduler_partitions")
            plan = Plan(frozenset(full), shards, sched)
            if gate(plan):
                continue
            # one engineer-week priced at 5k, run cost over a year
            score = eng_weeks(plan.levers) * 5_000 + usd_month(plan, growth) * 12
            if best and score >= best[0]:
                continue
            if not over(plan, growth):
                best = (score, plan)
    return best[1] if best else None


def growth_at(month: float, target: float) -> float:
    return target ** (month / HORIZON_MONTHS)


def breaks_month(component: str, target: float, plan: Plan | None = None) -> int | None:
    plan = plan or Plan()
    for m in range(HORIZON_MONTHS + 1):
        row = next(c for c in component_util(plan, growth_at(m, target)) if c["id"] == component)
        if row["util"] > SATURATED:
            return m
    return None


def roadmap(plan: Plan, target: float, engineers: int) -> list[dict]:
    """Orders changes by the month the problem they fix arrives, prerequisites first."""
    base = {c: breaks_month(c, target) for c in
            ("db_writes", "claims", "scheduler", "workers", "storage", "connections")}
    fixes = {
        "redis_dispatch": ("claims", "db_writes"), "clickhouse_history": ("storage", "db_writes"),
        "vitess_shards": ("db_writes", "storage"), "scheduler_partitions": ("scheduler",),
        "worker_autoscale": ("workers",), "connection_pooler": ("connections",),
        "batch_claim": ("claims", "db_writes"),
    }

    def due(i: str) -> int:
        months = [base[c] for c in fixes.get(i, ()) if base[c] is not None]
        return min(months, default=HORIZON_MONTHS)

    deadline = {i: due(i) for i in plan.levers}
    for i in plan.levers:
        for n in LEVERS[i].needs:
            if n in deadline:
                deadline[n] = min(deadline[n], deadline[i])

    order: list[str] = []

    def add(i: str) -> None:
        if i in order or i not in plan.levers:
            return
        for n in LEVERS[i].needs:
            add(n)
        order.append(i)

    for i in sorted(plan.levers, key=lambda x: (deadline[x], x)):
        add(i)

    # 60% of the team's time goes to roadmap work, the rest to on-call and support
    per_month = engineers * 4.33 * 0.6
    done = 0.0
    out = []
    for i in order:
        start = done / per_month
        done += LEVERS[i].eng_weeks
        lands = done / per_month
        out.append({
            "id": i, "name": LEVERS[i].name, "eng_weeks": LEVERS[i].eng_weeks,
            "start_month": round(start, 1), "lands_month": round(lands, 1),
            "needed_month": deadline[i], "late": lands > deadline[i],
        })
    return out


def day_backlog(plan: Plan, growth: float) -> dict:
    """Hour-by-hour backlog over one day with a morning and an end-of-day batch peak."""
    rows = component_util(plan, growth)
    peak = next(r for r in rows if r["id"] == "claims")["demand"]
    limits = [peak * r["capacity"] / r["demand"] for r in rows
              if r["id"] in ("claims", "scheduler", "workers", "db_writes") and r["demand"]]
    capacity = min(limits)
    avg = peak / PEAK_FACTOR
    shape = [.35, .3, .3, .3, .35, .5, .8, 1.2, 1.7, 1.6, 1.3, 1.1,
             1.0, 1.0, 1.0, 1.1, 1.3, 2.2, 3.0, 2.4, 1.3, .8, .5, .4]
    backlog, series, worst = 0.0, [], 0.0
    for h in shape:
        backlog = max(0.0, backlog + (avg * h - capacity) * 3600)
        wait = backlog / capacity / 60
        worst = max(worst, wait)
        series.append(round(wait, 1))
    return {"wait_minutes": series, "worst_minutes": round(worst, 1), "capacity": round(capacity)}
