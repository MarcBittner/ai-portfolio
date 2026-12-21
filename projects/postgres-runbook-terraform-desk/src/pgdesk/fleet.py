"""Synthetic Postgres fleet on RDS and the capacity findings read from it."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

CLASSES = ["db.t4g.large", "db.r6g.large", "db.r6g.xlarge", "db.r6g.2xlarge", "db.r6g.4xlarge"]
VCPU = {"db.t4g.large": 2, "db.r6g.large": 2, "db.r6g.xlarge": 4, "db.r6g.2xlarge": 8, "db.r6g.4xlarge": 16}
MAX_CONN = {"db.t4g.large": 400, "db.r6g.large": 800, "db.r6g.xlarge": 1600, "db.r6g.2xlarge": 3200, "db.r6g.4xlarge": 5000}
WRAP_LIMIT = 2_000_000_000
WRAP_WARN = 1_200_000_000


@dataclass
class Db:
    name: str
    role: str
    instance_class: str
    cpu_pct: int
    connections: int
    storage_gb: int
    storage_used_gb: int
    replicas: int
    replica_lag_s: int
    txid_age: int
    multi_az: bool = True
    engine: str = "16.3"
    meta: dict = field(default_factory=dict)


def initial() -> dict[str, Db]:
    rows = [
        Db("ledger-primary", "ledger of record", "db.r6g.xlarge", 78, 1210, 1000, 810, 1, 3, 240_000_000),
        Db("payments-api", "payment orders", "db.r6g.large", 91, 690, 500, 330, 0, 0, 310_000_000),
        Db("events-store", "event log", "db.r6g.2xlarge", 42, 1480, 4000, 3720, 2, 14, 1_450_000_000),
        Db("reporting", "analytics reads", "db.r6g.large", 35, 280, 800, 410, 1, 2, 400_000_000),
        Db("webhooks", "webhook delivery", "db.t4g.large", 58, 360, 200, 120, 0, 0, 120_000_000, multi_az=False),
    ]
    return {d.name: d for d in rows}


def fresh() -> dict[str, Db]:
    return copy.deepcopy(initial())


def findings(d: Db) -> list[dict]:
    out: list[dict] = []
    if d.cpu_pct >= 85:
        out.append({"id": "cpu", "level": "act", "text": f"CPU at {d.cpu_pct}% of {VCPU[d.instance_class]} vCPUs: a traffic spike will queue queries.", "runbook": "resize"})
    elif d.cpu_pct >= 70:
        out.append({"id": "cpu", "level": "watch", "text": f"CPU at {d.cpu_pct}%: under 30% headroom.", "runbook": "resize" if d.replicas == 0 else "replica"})
    cap = MAX_CONN[d.instance_class]
    if d.connections / cap >= 0.8:
        out.append({"id": "conn", "level": "act", "text": f"{d.connections} of {cap} connections used ({d.connections * 100 // cap}%). Add pooling or a larger class.", "runbook": "resize"})
    if d.storage_used_gb / d.storage_gb >= 0.9:
        out.append({"id": "disk", "level": "act", "text": f"Storage {d.storage_used_gb} of {d.storage_gb} GB used ({d.storage_used_gb * 100 // d.storage_gb}%): the volume fills in days, not weeks.", "runbook": "storage"})
    if d.txid_age >= WRAP_WARN:
        out.append({"id": "txid", "level": "act", "text": f"Oldest transaction id is {d.txid_age:,} old of a {WRAP_LIMIT:,} limit. Past the limit Postgres stops accepting writes.", "runbook": "freeze"})
    if d.replica_lag_s >= 10:
        out.append({"id": "lag", "level": "watch", "text": f"Replica lag {d.replica_lag_s}s: reads from the replica are stale.", "runbook": None})
    if not d.multi_az and d.role != "analytics reads":
        out.append({"id": "az", "level": "watch", "text": "Single AZ: an AZ outage is an outage of this database.", "runbook": None})
    return out


def view(fleet: dict[str, Db]) -> list[dict]:
    rows = []
    for d in fleet.values():
        f = findings(d)
        status = "act" if any(x["level"] == "act" for x in f) else "watch" if f else "ok"
        rows.append({**{k: v for k, v in d.__dict__.items() if k != "meta"}, "max_connections": MAX_CONN[d.instance_class], "vcpu": VCPU[d.instance_class], "status": status, "findings": f})
    return rows
