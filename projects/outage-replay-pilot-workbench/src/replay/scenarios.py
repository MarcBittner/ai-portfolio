"""Seeded synthetic outages: logs, trace spans and change events over a 30-minute
window. Minutes 0-8 are the baseline. A fault starts at a seed-dependent minute
(10-13) and the alert fires three minutes later. The ground truth (which change
caused it, which log templates and services carry the evidence) is stored beside
the data and used only for grading, never by the analysis."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from functools import lru_cache

BASE_END = 480
WINDOW_END = 1800
ALERT_LAG = 180
TICKS = (0, 2, 5, 10)
SERVICES = ("web", "orders", "payments", "db", "cache", "network", "reports", "docs")
EDGES = {
    ("web", "orders"): 120.0,
    ("orders", "db"): 15.0,
    ("orders", "cache"): 2.0,
    ("orders", "payments"): 80.0,
    ("payments", "db"): 12.0,
}
NEIGHBOURS = {
    "web": {"orders"},
    "orders": {"web", "db", "cache", "payments"},
    "payments": {"orders", "db"},
    "db": {"orders", "payments"},
    "cache": {"orders"},
    "network": set(SERVICES),
    "reports": set(),
    "docs": set(),
}


def norm(msg: str) -> str:
    return re.sub(r"\d+", "<N>", msg)


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    stack: str
    cause_kind: str | None
    manual_minutes: int
    gold_services: frozenset
    guided: bool


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("connection-pool-shrunk", "Orders time out after a release",
             "Checkout 504s are paging on-call. A release went out a few minutes earlier.",
             "Kubernetes, Postgres, a deploy pipeline", "deploy", 47,
             frozenset({"orders", "web", "db"}), True),
    Scenario("cache-ttl-flag", "Database saturated, no deploy",
             "Database CPU and order latency are climbing. Nothing was released.",
             "Redis, Postgres, a feature-flag service", "flag", 52,
             frozenset({"orders", "db"}), True),
    Scenario("security-group-narrowed", "Payments cannot reach the database",
             "Payment charges are failing. Application code did not change.",
             "Terraform, AWS security groups, Kubernetes", "iac", 61,
             frozenset({"payments", "orders", "db"}), True),
    Scenario("latency-blip", "Latency alert with no cause",
             "p95 on web crossed its threshold for a few minutes.",
             "any", None, 25, frozenset(), False),
)}

FAULT_LOGS = {
    "connection-pool-shrunk": [
        ("orders", "ERROR", "ConnectionPool timeout: no free connection after {a}ms (pool_size=5)",
         lambda r: {"a": r.randint(3000, 3100)}),
        ("web", "ERROR", "upstream orders returned 504 after {a}ms",
         lambda r: {"a": r.randint(3100, 3300)}),
        ("orders", "WARN", "request queue depth {a} above limit 50",
         lambda r: {"a": r.randint(60, 400)}),
    ],
    "cache-ttl-flag": [
        ("orders", "WARN", "cache miss ratio {a}% for key family catalog",
         lambda r: {"a": r.randint(94, 99)}),
        ("db", "WARN", "slow query {a}ms: SELECT * FROM catalog WHERE sku = ?",
         lambda r: {"a": r.randint(900, 2400)}),
        ("db", "ERROR", "too many connections ({a}/200)",
         lambda r: {"a": r.randint(196, 200)}),
    ],
    "security-group-narrowed": [
        ("payments", "ERROR", "connect ETIMEDOUT 10.0.2.{a}:5432",
         lambda r: {"a": r.randint(10, 99)}),
        ("payments", "ERROR", "charge failed: database unreachable after 3 retries",
         lambda r: {}),
        ("orders", "WARN", "payments call failed with status 502 in {a}ms",
         lambda r: {"a": r.randint(5000, 5200)}),
    ],
}
BASELINE_NOISE = [
    ("web", "INFO", "request handled in {a}ms", lambda r: {"a": r.randint(40, 190)}),
    ("orders", "INFO", "order {a} created", lambda r: {"a": r.randint(1000, 99999)}),
    ("payments", "INFO", "charge {a} captured", lambda r: {"a": r.randint(1000, 99999)}),
    ("db", "INFO", "checkpoint complete: {a} buffers written", lambda r: {"a": r.randint(100, 900)}),
    ("orders", "WARN", "gc pause {a}ms", lambda r: {"a": r.randint(60, 140)}),
    ("web", "WARN", "client closed connection early after {a}ms",
     lambda r: {"a": r.randint(10, 90)}),
]
CHANGES = {
    "connection-pool-shrunk": (
        "deploy", "orders", "orders v2.14 deploy: config db.pool_size 50 -> 5"),
    "cache-ttl-flag": (
        "flag", "orders", "flag cache.ttl_seconds 300 -> 0 for orders, rollout 100%"),
    "security-group-narrowed": (
        "iac", "network",
        "terraform apply: security group db_ingress port 5432 narrowed from "
        "10.0.0.0/16 to 10.0.1.0/24"),
}
FAULT_EDGES = {
    "connection-pool-shrunk": (("orders", "db"), ("web", "orders")),
    "cache-ttl-flag": (("orders", "db"),),
    "security-group-narrowed": (("payments", "db"), ("orders", "payments")),
}


def _fault_spans(scenario_id: str, spans: list[dict], rng: random.Random, onset: int) -> None:
    for s in spans:
        if s["t"] < onset or (s["src"], s["dst"]) not in FAULT_EDGES[scenario_id]:
            continue
        if scenario_id == "connection-pool-shrunk":
            s["dur"] = round(rng.uniform(3000, 3100), 1)
            s["status"] = "error" if rng.random() < 0.7 else "ok"
        elif scenario_id == "cache-ttl-flag":
            s["dur"] = round(s["dur"] * rng.uniform(40, 90), 1)
        else:
            s["dur"] = round(rng.uniform(5000, 5200), 1)
            s["status"] = "error"


@lru_cache(maxsize=64)
def generate(scenario_id: str, seed: int = 0) -> dict:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    onset = rng.randint(10, 13) * 60 + rng.randint(0, 40)
    alert = onset + ALERT_LAG
    logs: list[dict] = []
    spans: list[dict] = []
    changes: list[dict] = []

    def add_log(t, svc, level, tmpl, vals):
        logs.append({"t": t, "svc": svc, "level": level, "msg": tmpl.format(**vals)})

    for minute in range(WINDOW_END // 60):
        for svc, level, tmpl, gen in BASELINE_NOISE:
            n = 3 if level == "INFO" else rng.choice((0, 1, 1, 2))
            for _ in range(n):
                add_log(minute * 60 + rng.randint(0, 59), svc, level, tmpl, gen(rng))
        for (src, dst), mean in EDGES.items():
            for _ in range(2):
                t = minute * 60 + rng.randint(0, 59)
                dur = round(rng.lognormvariate(0, 0.25) * mean, 1)
                spans.append({"t": t, "src": src, "dst": dst, "dur": dur, "status": "ok"})

    changes.append({"t": 150, "kind": "deploy", "svc": "docs",
                    "desc": "docs site v8.2 deploy: static pages only"})
    changes.append({"t": onset - 70, "kind": "config", "svc": "orders",
                    "desc": "orders log_level info -> debug on one pod"})
    kind = sc.cause_kind
    if kind:
        ckind, csvc, cdesc = CHANGES[scenario_id]
        changes.append({"t": onset - rng.randint(20, 50), "kind": ckind, "svc": csvc,
                        "desc": cdesc, "gold": True})
        for svc, level, tmpl, gen in FAULT_LOGS[scenario_id]:
            for minute in range(onset // 60, WINDOW_END // 60):
                k = minute - onset // 60
                for _ in range(min(10, 2 + 2 * k)):
                    t = max(onset, minute * 60 + rng.randint(0, 59))
                    add_log(t, svc, level, tmpl, gen(rng))
        _fault_spans(scenario_id, spans, rng, onset)
        changes.append({"t": alert + 100, "kind": "autoscale", "svc": "orders",
                        "desc": "autoscaler: orders replicas 4 -> 6"})
    else:
        for _ in range(3):
            add_log(alert - rng.randint(0, 120), "web", "WARN",
                    "slow client upload {a}ms", {"a": rng.randint(800, 1500)})
        for s in spans:
            if (s["src"], s["dst"]) == ("web", "orders") and alert - 120 <= s["t"] <= alert + 60:
                s["dur"] = round(s["dur"] * 2.6, 1)

    changes.sort(key=lambda c: c["t"])
    gold_change = None
    for i, c in enumerate(changes, 1):
        c["id"] = f"C{i}"
        if c.pop("gold", False):
            gold_change = c["id"]
    logs.sort(key=lambda x: x["t"])
    for i, e in enumerate(logs, 1):
        e["id"] = f"L{i}"
    spans.sort(key=lambda x: x["t"])
    for i, e in enumerate(spans, 1):
        e["id"] = f"T{i}"
    gold_templates = sorted({norm(t.format(**g(random.Random(0))))
                             for _, _, t, g in FAULT_LOGS.get(scenario_id, [])})
    return {"scenario": scenario_id, "seed": seed, "onset": onset, "alert": alert,
            "logs": logs, "spans": spans, "changes": changes,
            "gold": {"change": gold_change, "templates": gold_templates,
                     "services": sorted(sc.gold_services)}}
