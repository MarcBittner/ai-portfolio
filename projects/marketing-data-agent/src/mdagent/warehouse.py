"""Synthetic customer warehouse, built deterministically in memory (SQLite).

Four tables shaped like a marketing warehouse. There is no name, email or phone column:
the agent can only reach aggregates and opted-in audience counts.
"""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass, field

SEGMENTS = ["vip", "loyal", "new", "lapsed"]
REGIONS = ["na-west", "na-east", "emea", "apac"]
PLANS = ["free", "pro", "team"]
CHANNELS = ["email", "sms", "push"]

SCHEMA = {
    "customers": ["customer_id", "segment", "region", "plan", "signup_date", "ltv", "email_opt_in"],
    "orders": ["order_id", "customer_id", "order_date", "amount", "source"],
    "campaigns": ["campaign_id", "name", "channel", "start_date"],
    "sends": ["send_id", "campaign_id", "customer_id", "opened", "clicked", "converted", "revenue"],
}

CAMPAIGNS = [
    ("c1", "Spring welcome series", "email", "2026-03-01"),
    ("c2", "VIP early access", "email", "2026-03-15"),
    ("c3", "Win-back 20 percent", "email", "2026-04-02"),
    ("c4", "Flash sale alert", "sms", "2026-04-10"),
    ("c5", "Cart reminder", "push", "2026-04-18"),
    ("c6", "Loyalty points bonus", "push", "2026-05-01"),
    ("c7", "Referral push", "sms", "2026-05-12"),
    ("c8", "Summer launch teaser", "email", "2026-05-20"),
]

_SEG_W = [0.12, 0.28, 0.35, 0.25]
_SEG_LTV = {"vip": 900, "loyal": 420, "new": 60, "lapsed": 140}
_CH_BASE = {"email": (0.34, 0.09, 0.025), "sms": (0.62, 0.17, 0.045), "push": (0.28, 0.07, 0.018)}
_SEG_MULT = {"vip": 1.6, "loyal": 1.25, "new": 0.9, "lapsed": 0.45}


@dataclass
class Warehouse:
    con: sqlite3.Connection
    raw: dict[str, list[tuple]] = field(default_factory=dict)


def build(seed: int = 7, customers: int = 1200) -> Warehouse:
    rnd = random.Random(seed)
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.executescript(
        """
        CREATE TABLE customers(customer_id INTEGER PRIMARY KEY, segment TEXT, region TEXT,
          plan TEXT, signup_date TEXT, ltv REAL, email_opt_in INTEGER);
        CREATE TABLE orders(order_id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT,
          amount REAL, source TEXT);
        CREATE TABLE campaigns(campaign_id TEXT PRIMARY KEY, name TEXT, channel TEXT,
          start_date TEXT);
        CREATE TABLE sends(send_id INTEGER PRIMARY KEY, campaign_id TEXT, customer_id INTEGER,
          opened INTEGER, clicked INTEGER, converted INTEGER, revenue REAL);
        """
    )
    raw: dict[str, list[tuple]] = {k: [] for k in SCHEMA}
    for cid in range(1, customers + 1):
        seg = rnd.choices(SEGMENTS, _SEG_W)[0]
        region = rnd.choices(REGIONS, [0.3, 0.25, 0.28, 0.17])[0]
        plan = rnd.choices(PLANS, [0.5, 0.35, 0.15])[0]
        month = rnd.randint(1, 12) if seg != "new" else rnd.randint(9, 12)
        signup = f"2025-{month:02d}-{rnd.randint(1, 28):02d}"
        ltv = round(_SEG_LTV[seg] * rnd.uniform(0.6, 1.5), 2)
        opt = 1 if rnd.random() < (0.55 if seg == "lapsed" else 0.82) else 0
        raw["customers"].append((cid, seg, region, plan, signup, ltv, opt))
    oid = 0
    for c in raw["customers"]:
        n = {"vip": 6, "loyal": 4, "new": 1, "lapsed": 2}[c[1]] + rnd.randint(0, 2)
        for _ in range(n):
            oid += 1
            m = rnd.randint(1, 6)
            raw["orders"].append(
                (oid, c[0], f"2026-{m:02d}-{rnd.randint(1, 28):02d}",
                 round(rnd.uniform(12, 140) * (1.8 if c[1] == "vip" else 1), 2),
                 rnd.choices(["web", "app", "store"], [0.5, 0.35, 0.15])[0]))
    raw["campaigns"] = list(CAMPAIGNS)
    sid = 0
    chan_of = {k[0]: k[2] for k in CAMPAIGNS}
    for c in raw["customers"]:
        for camp in rnd.sample([k[0] for k in CAMPAIGNS], 4):
            ch = chan_of[camp]
            if ch == "email" and not c[6]:
                continue
            po, pc, pv = (p * _SEG_MULT[c[1]] for p in _CH_BASE[ch])
            o = rnd.random() < po
            k = o and rnd.random() < pc / po
            v = k and rnd.random() < pv / pc
            sid += 1
            raw["sends"].append((sid, camp, c[0], int(o), int(k), int(v),
                                 round(rnd.uniform(25, 120), 2) if v else 0.0))
    for table, rows in raw.items():
        ph = ",".join("?" * len(SCHEMA[table]))
        con.executemany(f"INSERT INTO {table} VALUES ({ph})", rows)
    con.commit()
    return Warehouse(con, raw)
