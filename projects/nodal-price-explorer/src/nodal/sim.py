"""Invented market: 48 nodes, a week of 15 minute real-time prices and hourly day-ahead prices."""

import math
import random
from datetime import datetime, timedelta

STEP = timedelta(minutes=15)
NOW = datetime(2026, 7, 14, 17, 30)
START = NOW - timedelta(days=7) + STEP
CENTRES = {"North": (50, 18), "West": (20, 50), "Coast": (80, 55), "South": (48, 80)}
PREFIX = {"North": "NTH", "West": "WST", "Coast": "CST", "South": "STH"}


def nodes() -> list[dict]:
    rng = random.Random(7)
    out = []
    for zone, (cx, cy) in CENTRES.items():
        out.append({"code": f"{PREFIX[zone]}_HUB", "kind": "hub", "zone": zone, "x": cx, "y": cy})
        for i in range(1, 12):
            angle, radius = i * 2 * math.pi / 11, 9 + 5 * (i % 2)
            kind = "gen" if i % 3 else "load"
            out.append({
                "code": f"{PREFIX[zone]}_{kind.upper()}_{i:02d}", "kind": kind, "zone": zone,
                "x": round(cx + radius * math.cos(angle) + rng.uniform(-1, 1), 1),
                "y": round(cy + radius * math.sin(angle) + rng.uniform(-1, 1), 1),
            })
    return out


def price(node: dict, ts: datetime, market: str) -> dict:
    """Deterministic per node, time and market ('rt' or 'da')."""
    rt = market == "rt"
    hour = ts.hour + ts.minute / 60
    rng = random.Random(f"{node['code']}|{ts.isoformat()}|{market}")
    energy = 34 + 26 * math.exp(-((hour - 17.5) ** 2) / 9) + 8 * math.exp(-((hour - 7.5) ** 2) / 4)
    if rt:
        energy += random.Random(f"{ts.isoformat()}|system").uniform(-4, 4)
    congestion = rng.uniform(-1.5, 1.5)
    seed = sum(map(ord, node["code"])) % 10
    if node["zone"] == "Coast" and 15.5 <= hour <= 19:
        # The load pocket binds harder on the last day, and only real time sees it.
        surge = 140 if rt and ts.date() == NOW.date() else 18
        congestion += surge * (0.6 + seed / 20) * (1.0 if node["kind"] != "gen" else 0.7)
    if node["zone"] == "West" and (hour >= 22 or hour <= 4):
        congestion -= (38 if rt else 22) * (0.5 + seed / 12) * (1.0 if node["kind"] == "gen" else 0.3)
    loss = (CENTRES[node["zone"]][1] - 50) / 40 + rng.uniform(-0.3, 0.3)
    energy, congestion, loss = round(energy, 2), round(congestion, 2), round(loss, 2)
    return {"lmp": round(energy + congestion + loss, 2), "energy": energy, "congestion": congestion, "loss": loss}


def feed(ts: datetime, tick: int) -> list[dict]:
    """The next interval as it arrives from upstream, with one broken row like real feeds have."""
    rows = [{"node_code": n["code"], "ts": ts, **price(n, ts, "rt")} for n in nodes()]
    bad = rows[(tick * 13 + 25) % len(rows)]
    fault = tick % 3
    if fault == 0:
        bad["lmp"] = round(bad["lmp"] + 40, 2)
    elif fault == 1:
        bad["lmp"] = bad["energy"] = 99999.0
    else:
        bad["congestion"] = None
    return rows
