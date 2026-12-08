"""Deterministic synthetic telemetry for a small MySQL, PostgreSQL and Redis fleet.

Each scenario is a 60-minute window: minutes 0-39 are the baseline, 40-59 the window the
alert fired on. One fault is injected per scenario (the stored ground truth); the other
hosts carry noise and confounders that look suspicious but are not the cause.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

BASE_END = 40
WINDOW_END = 60
WINDOWS = {"baseline": (0, BASE_END), "incident": (BASE_END, WINDOW_END), "all": (0, WINDOW_END)}

HOSTS: dict[str, dict] = {
    "pg-orders-1": {"engine": "postgres", "role": "primary", "peer": "pg-orders-2"},
    "pg-orders-2": {"engine": "postgres", "role": "replica", "peer": "pg-orders-1"},
    "mysql-billing-1": {"engine": "mysql", "role": "primary", "peer": "mysql-billing-2"},
    "mysql-billing-2": {"engine": "mysql", "role": "replica", "peer": "mysql-billing-1"},
    "redis-sessions": {"engine": "redis", "role": "cache", "peer": None},
    "redis-catalog": {"engine": "redis", "role": "cache", "peer": None},
}

BASE = {
    "pg-orders-1": {"p95_ms": 38, "cpu_pct": 42, "conns": 90, "write_mb_s": 9},
    "pg-orders-2": {"p95_ms": 31, "cpu_pct": 35, "conns": 40, "repl_lag_s": 0.4},
    "mysql-billing-1": {"p95_ms": 22, "cpu_pct": 38, "conns": 160, "write_mb_s": 6},
    "mysql-billing-2": {"p95_ms": 25, "cpu_pct": 30, "conns": 60, "repl_lag_s": 1.2},
    "redis-sessions": {"hit_rate": 0.985, "evictions": 0.0, "mem_pct": 61, "p95_ms": 0.8,
                       "conns": 420},
    "redis-catalog": {"hit_rate": 0.97, "evictions": 0.2, "mem_pct": 68, "p95_ms": 1.1,
                      "conns": 300},
}

TERRAFORM = {
    "postgres": {"shared_buffers": "8GB", "work_mem": "64MB", "max_connections": "200",
                 "random_page_cost": "1.1"},
    "mysql": {"innodb_buffer_pool_size": "24G", "innodb_flush_log_at_trx_commit": "1",
              "max_connections": "500", "sync_binlog": "1"},
    "redis": {"maxmemory": "12gb", "maxmemory-policy": "allkeys-lru"},
}

APPS = ("orders-api", "payments-api", "reports-worker", "admin-console")
APP_SHARE = (0.55, 0.30, 0.12, 0.03)

TABLES = {
    "orders": {"rows": 48_000_000, "row_bytes": 140,
               "n_distinct": {"id": 48_000_000, "customer_id": 2_000_000, "status": 5,
                              "created_at": 40_000_000, "merchant_id": 20_000,
                              "total": 900_000},
               "indexes": [{"name": "orders_pkey", "cols": ["id"]},
                           {"name": "idx_orders_created_at", "cols": ["created_at"]}]},
    "payments": {"rows": 120_000_000, "row_bytes": 100,
                 "n_distinct": {"id": 120_000_000, "merchant_id": 20_000,
                                "created_at": 100_000_000, "status": 4},
                 "indexes": [{"name": "payments_pkey", "cols": ["id"]},
                             {"name": "idx_payments_merchant_created",
                              "cols": ["merchant_id", "created_at"]}]},
    "invoices": {"rows": 30_000_000, "row_bytes": 180,
                 "n_distinct": {"id": 30_000_000, "account_id": 900_000, "issued_at": 25_000_000},
                 "indexes": [{"name": "invoices_pkey", "cols": ["id"]},
                             {"name": "idx_invoices_account", "cols": ["account_id"]}]},
}

QUERIES = {
    "q-orders-by-id": {
        "sql": "SELECT * FROM orders WHERE id = $1", "table": "orders", "eq": ["id"],
        "order_by": None, "limit": 1, "host": "pg-orders-1", "app": "orders-api"},
    "q-payments-recent": {
        "sql": "SELECT * FROM payments WHERE merchant_id = $1 ORDER BY created_at DESC LIMIT 50",
        "table": "payments", "eq": ["merchant_id"], "order_by": "created_at", "limit": 50,
        "host": "pg-orders-1", "app": "payments-api"},
    "q-invoice-by-account": {
        "sql": "SELECT * FROM invoices WHERE account_id = ? ORDER BY issued_at DESC LIMIT 10",
        "table": "invoices", "eq": ["account_id"], "order_by": "issued_at", "limit": 10,
        "host": "mysql-billing-2", "app": "billing-api"},
    "q-orders-history": {
        "sql": ("SELECT id, total, status, created_at FROM orders WHERE customer_id = $1 "
                "AND status = $2 ORDER BY created_at DESC LIMIT 20"),
        "table": "orders", "eq": ["customer_id", "status"], "order_by": "created_at",
        "limit": 20, "host": "pg-orders-1", "app": "orders-api"},
}


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    alert_host: str
    alert_signal: str
    cause: str
    dimension: str | None
    value: str | None
    action: str | None
    fix: str | None
    guided: bool


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("missing-index", "Orders database p95 up after a release",
             "p95 on pg-orders-1 is far over its threshold and CPU is climbing.",
             "pg-orders-1", "p95_ms", "missing_index", "query", "q-orders-history",
             "create_index", "customer_id,status,created_at", True),
    Scenario("replica-lag", "Billing replica falling behind",
             "Replication lag on mysql-billing-2 passed its alert and keeps growing.",
             "mysql-billing-2", "repl_lag_s", "replication_lag_batch", "job",
             "ledger-backfill", "throttle_job", "ledger-backfill", True),
    Scenario("cache-eviction", "Catalog cache hit rate collapsing",
             "Hit rate on redis-catalog dropped and the orders database is busier.",
             "redis-catalog", "hit_rate", "cache_eviction", "host", "redis-catalog",
             "resize_cache_node", "redis-catalog:maxmemory", False),
    Scenario("connection-leak", "Orders database near max connections",
             "Connection saturation on pg-orders-1 passed its alert.",
             "pg-orders-1", "conns_pct", "connection_leak", "app", "reports-worker",
             "set_connection_limit", "reports-worker", False),
    Scenario("parameter-drift", "Billing replica slow after a console change",
             "p95 on mysql-billing-2 tripled; the same queries are fine on its primary.",
             "mysql-billing-2", "p95_ms", "config_drift", "parameter",
             "mysql-billing-2:innodb_buffer_pool_size", "terraform_apply",
             "mysql-billing-2:innodb_buffer_pool_size", False),
    Scenario("backup-blip", "Replica latency alert at night",
             "p95 on pg-orders-2 crossed its threshold for a few minutes.",
             "pg-orders-2", "p95_ms", "false_alarm", None, None, None, None, True),
)}


@dataclass
class Fleet:
    scenario: str
    seed: int
    series: dict[tuple[str, str], list[float]] = field(default_factory=dict)
    slow: list[dict] = field(default_factory=list)
    conn_by_app: dict[str, list[list[float]]] = field(default_factory=dict)
    events: list[dict] = field(default_factory=list)
    params: dict[str, dict[str, str]] = field(default_factory=dict)


def _ramp(t: int, lead: int = 4) -> float:
    return min(1.0, max(0.0, (t - BASE_END + 1) / lead))


def _noisy(rng: random.Random, v: float, pct: float = 0.04) -> float:
    return v * (1 + rng.gauss(0, pct))


def generate(scenario_id: str, seed: int = 0) -> Fleet:
    rng = random.Random(f"{scenario_id}:{seed}")
    fl = Fleet(scenario_id, seed)
    for host, base in BASE.items():
        for name, v in base.items():
            fl.series[(host, name)] = [max(0.0, _noisy(rng, v)) for _ in range(WINDOW_END)]
    fl.params = {h: dict(TERRAFORM[m["engine"]]) for h, m in HOSTS.items()}
    fl.events = [{"ts": 12, "host": "mysql-billing-1", "kind": "deploy", "actor": "ci",
                  "detail": "billing-api 3e91ab2 (no schema change)"},
                 {"ts": 30, "host": "redis-sessions", "kind": "deploy", "actor": "ci",
                  "detail": "session-svc 5d02c71 (TTL unchanged)"}]
    shares = [[max(0.0, _noisy(rng, 90 * s, 0.05)) for _ in range(WINDOW_END)]
              for s in APP_SHARE]
    fl.conn_by_app["pg-orders-1"] = shares

    _background_slow(rng, fl)
    s = scenario_id
    inc = range(BASE_END, WINDOW_END)
    ser = fl.series
    if s == "missing-index":
        fl.events.append({"ts": 39, "host": "pg-orders-1", "kind": "deploy", "actor": "ci",
                          "detail": "orders-api 7be21f0 (adds order history endpoint)"})
        for t in inc:
            r = _ramp(t, 3)
            ser[("pg-orders-1", "p95_ms")][t] *= 1 + 8 * r
            ser[("pg-orders-1", "cpu_pct")][t] = min(97, ser[("pg-orders-1", "cpu_pct")][t]
                                                     + 46 * r)
            for _ in range(rng.randint(14, 20)):
                fl.slow.append(_slow(rng, t, "q-orders-history", 1800, 4200, 47_900_000))
    elif s == "replica-lag":
        fl.events.append({"ts": 41, "host": "mysql-billing-1", "kind": "job_start",
                          "actor": "finance-batch", "detail": "ledger-backfill"})
        fl.events.append({"ts": 30, "host": "mysql-billing-1", "kind": "deploy", "actor": "ci",
                          "detail": "billing-api 8c4d1e9 (no schema change)"})
        for t in inc:
            r = max(0.0, (t - 40) / 19)
            ser[("mysql-billing-1", "write_mb_s")][t] *= 1 + 6 * min(1, _ramp(t, 2))
            ser[("mysql-billing-2", "repl_lag_s")][t] = _noisy(rng, 1.2 + 140 * r ** 1.3, 0.03)
            ser[("mysql-billing-1", "p95_ms")][t] *= 1.25
    elif s == "cache-eviction":
        fl.events.append({"ts": 38, "host": "redis-catalog", "kind": "deploy", "actor": "ci",
                          "detail": "catalog-svc 9ad31f4 (product detail cached, larger values)"})
        for t in inc:
            r = _ramp(t, 5)
            ser[("redis-catalog", "mem_pct")][t] = 68 + 32 * r
            ser[("redis-catalog", "evictions")][t] = 5200 * r * rng.uniform(0.9, 1.1) + 0.2
            ser[("redis-catalog", "hit_rate")][t] = 0.97 - 0.19 * r
            ser[("pg-orders-1", "p95_ms")][t] *= 1 + 0.5 * r
    elif s == "connection-leak":
        for t in inc:
            r = min(1.0, (t - 39) / 12)
            shares[2][t] = 11 + 100 * r
            ser[("pg-orders-1", "p95_ms")][t] *= 1 + 0.3 * r
        fl.events.append({"ts": 40, "host": "pg-orders-1", "kind": "deploy", "actor": "ci",
                          "detail": "reports-worker c11d4aa (new nightly export)"})
    elif s == "parameter-drift":
        fl.events.append({"ts": 39, "host": "mysql-billing-2", "kind": "config_change",
                          "actor": "console-session",
                          "detail": "innodb_buffer_pool_size 24G -> 4G"})
        fl.params["mysql-billing-2"]["innodb_buffer_pool_size"] = "4G"
        for t in inc:
            ser[("mysql-billing-2", "p95_ms")][t] *= 1 + 2.8 * _ramp(t, 3)
            ser[("mysql-billing-2", "cpu_pct")][t] += 18
    elif s == "backup-blip":
        fl.events.append({"ts": 50, "host": "pg-orders-2", "kind": "maintenance",
                          "actor": "scheduler", "detail": "nightly snapshot window 50-54"})
        for t in range(50, 54):
            ser[("pg-orders-2", "p95_ms")][t] *= 2.6
    ser[("pg-orders-1", "conns")] = [sum(a[t] for a in shares) for t in range(WINDOW_END)]
    fl.events.sort(key=lambda e: e["ts"])
    return fl


def _slow(rng, t, fp, lo, hi, examined):
    q = QUERIES[fp]
    return {"ts": t, "host": q["host"], "fingerprint": fp, "app": q["app"],
            "duration_ms": round(rng.uniform(lo, hi), 1),
            "rows_examined": int(examined * rng.uniform(0.95, 1.0)), "rows_returned": q["limit"]}


def _background_slow(rng, fl: Fleet) -> None:
    drift = fl.scenario == "parameter-drift"
    for t in range(WINDOW_END):
        for fp, lo, hi, ex in (("q-orders-by-id", 110, 190, 3),
                               ("q-payments-recent", 120, 260, 900),
                               ("q-invoice-by-account", 110, 220, 40)):
            if rng.random() < 0.5:
                mult = 3.5 if drift and fp == "q-invoice-by-account" and t >= BASE_END else 1
                row = _slow(rng, t, fp, lo * mult, hi * mult, ex)
                fl.slow.append(row)
        if fl.scenario == "parameter-drift" and t >= BASE_END:
            fl.slow.append(_slow(rng, t, "q-invoice-by-account", 380, 700, 40))
