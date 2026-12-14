"""Synthetic multi-tenant data-centre dataset in SQLite (a stand-in for PostgreSQL + TimescaleDB)."""

from __future__ import annotations

import math
import random
import sqlite3

T0 = 1_760_000_000 - (1_760_000_000 % 3600)
STEP = 300
DAYS = 3
POINTS = DAYS * 86400 // STEP
TENANTS = {"acme-colo": "Acme Colocation", "borealis-cloud": "Borealis Cloud", "cinder-ai": "Cinder AI Hosting"}

SCHEMA = """
CREATE TABLE asset(tenant_id TEXT NOT NULL, id TEXT NOT NULL, parent_id TEXT, type TEXT NOT NULL,
  name TEXT NOT NULL, capacity_kw REAL, schema_ver INTEGER NOT NULL DEFAULT 2, PRIMARY KEY(tenant_id, id));
CREATE TABLE point(tenant_id TEXT NOT NULL, id TEXT NOT NULL, asset_id TEXT NOT NULL, metric TEXT NOT NULL,
  unit TEXT NOT NULL, PRIMARY KEY(tenant_id, id));
CREATE TABLE reading(tenant_id TEXT NOT NULL, point_id TEXT NOT NULL, ts INTEGER NOT NULL, value REAL NOT NULL,
  quality INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(tenant_id, point_id, ts)) WITHOUT ROWID;
CREATE TABLE rollup_1h(tenant_id TEXT NOT NULL, point_id TEXT NOT NULL, bucket INTEGER NOT NULL, n INTEGER NOT NULL,
  avg REAL NOT NULL, min REAL NOT NULL, max REAL NOT NULL, PRIMARY KEY(tenant_id, point_id, bucket)) WITHOUT ROWID;
CREATE TABLE event(tenant_id TEXT NOT NULL, id INTEGER NOT NULL, ts INTEGER NOT NULL, asset_id TEXT NOT NULL,
  severity TEXT NOT NULL, text TEXT NOT NULL, PRIMARY KEY(tenant_id, id));
CREATE TABLE dead_letter(tenant_id TEXT NOT NULL, ts_received INTEGER NOT NULL, reason TEXT NOT NULL, body TEXT NOT NULL);
"""

METRICS = [("temp_c", "C"), ("power_kw", "kW"), ("humidity_pct", "%")]


def _wave(rng: random.Random, base: float, amp: float, ts: int, noise: float) -> float:
    return base + amp * math.sin(2 * math.pi * (ts % 86400) / 86400) + rng.gauss(0, noise)


def build(seed: int = 7) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(SCHEMA)
    rng = random.Random(seed)
    ev_id = 0
    for t_index, tenant in enumerate(TENANTS):
        sites = [(f"site-{t_index}{s}", f"Campus {chr(65 + s)}") for s in range(2)]
        for site_id, site_name in sites:
            db.execute("INSERT INTO asset VALUES(?,?,?,?,?,?,2)", (tenant, site_id, None, "site", site_name, None))
            for h in range(2):
                hall = f"{site_id}-h{h}"
                db.execute("INSERT INTO asset VALUES(?,?,?,?,?,?,2)", (tenant, hall, site_id, "hall", f"Hall {h + 1}", 1200.0))
                for r in range(3):
                    rack = f"{hall}-r{r}"
                    db.execute("INSERT INTO asset VALUES(?,?,?,?,?,?,2)", (tenant, rack, hall, "rack", f"Rack {r + 1}", 40.0))
                    for metric, unit in METRICS:
                        pid = f"{rack}.{metric}"
                        db.execute("INSERT INTO point VALUES(?,?,?,?,?)", (tenant, pid, rack, metric, unit))
                        base, amp, noise = {
                            "temp_c": (24.0, 2.0, 0.3),
                            "power_kw": (22.0 + 4 * t_index, 6.0, 0.8),
                            "humidity_pct": (45.0, 4.0, 0.7),
                        }[metric]
                        spike = rng.randrange(POINTS // 2, POINTS) if metric == "temp_c" and r == 1 and h == 0 else -1
                        rows = []
                        for i in range(POINTS):
                            ts = T0 + i * STEP
                            v = _wave(rng, base, amp, ts, noise)
                            if spike >= 0 and spike <= i < spike + 18:
                                v += 9.0
                            rows.append((tenant, pid, ts, round(v, 2), 0))
                        db.executemany("INSERT INTO reading VALUES(?,?,?,?,?)", rows)
                        if spike >= 0:
                            ev_id += 1
                            db.execute(
                                "INSERT INTO event VALUES(?,?,?,?,?,?)",
                                (
                                    tenant,
                                    ev_id,
                                    T0 + spike * STEP,
                                    rack,
                                    "warning",
                                    "Inlet temperature above 30 C for 90 minutes",
                                ),
                            )
    db.execute("""INSERT INTO rollup_1h SELECT tenant_id, point_id, ts - ts % 3600, count(*), avg(value), min(value), max(value)
                  FROM reading GROUP BY tenant_id, point_id, ts - ts % 3600""")
    db.commit()
    return db
