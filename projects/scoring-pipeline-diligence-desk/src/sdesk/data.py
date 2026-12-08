"""Seeded synthetic creator metrics shaped like a daily scoring feed, with switchable real-world defects."""
from __future__ import annotations

import math
import random

DEFECTS = ("duplicates", "bad_values", "zero_followers", "unit_drift", "stale_source", "bot_spike", "late_arrival")
CREATORS = 24
DAYS = 30
DRIFT_DAY = 23


def _handle(i: int) -> str:
    return f"creator-{i:02d}"


def generate(defects: set[str] | frozenset[str] = frozenset(), seed: int = 7) -> list[dict]:
    """Rows: creator, day, source, followers, views, engagements, ingested. Order is arrival order."""
    unknown = set(defects) - set(DEFECTS)
    if unknown:
        raise ValueError(f"unknown defects: {sorted(unknown)}")
    rng = random.Random(seed)
    rows: list[dict] = []
    for i in range(CREATORS):
        base = rng.uniform(2e3, 4e5)
        trend = rng.uniform(-0.01, 0.04)
        followers = base
        source = "B" if i % 3 == 0 else "A"
        for day in range(DAYS):
            followers *= 1 + trend * rng.uniform(0.3, 1.2) / 3
            views = max(50.0, base * 0.2 * math.exp(trend * day) * rng.uniform(0.8, 1.25))
            rows.append({"creator": _handle(i), "day": day, "source": source, "followers": round(followers),
                         "views": round(views), "engagements": round(views * rng.uniform(0.03, 0.09)),
                         "ingested": day})
    if "unit_drift" in defects:
        for r in rows:
            if r["source"] == "B" and r["day"] >= DRIFT_DAY:
                r["views"] = max(1, round(r["views"] / 1000))
                r["engagements"] = max(0, round(r["engagements"] / 1000))
    if "stale_source" in defects:
        rows = [r for r in rows if not (r["creator"] in (_handle(4), _handle(10)) and r["day"] >= DAYS - 6)]
    if "bot_spike" in defects:
        for r in rows:
            if r["creator"] == _handle(7) and r["day"] >= DAYS - 3:
                r["views"] *= 60
    if "zero_followers" in defects:
        for r in rows:
            if r["creator"] == _handle(13) and r["day"] < 9:
                r["followers"] = 0
    if "bad_values" in defects:
        bad = {(_handle(1), 25): None, (_handle(6), 20): -1, (_handle(12), 29): None, (_handle(17), 22): -1}
        for r in rows:
            k = (r["creator"], r["day"])
            if k in bad:
                r["views"] = None if bad[k] is None else -abs(r["views"])
    if "late_arrival" in defects:
        late = [r for r in rows if r["creator"] in (_handle(2), _handle(15)) and 20 <= r["day"] <= 26]
        for r in late:
            r["ingested"] = r["day"] + 4
        rows = [r for r in rows if r not in late] + late
    if "duplicates" in defects:
        dup = [dict(r) for r in rows if r["day"] % 11 == 5 and r["creator"][-2:] in ("01", "05", "09", "17", "20")]
        rows = rows + dup
    return rows


def clean_reference(seed: int = 7) -> list[dict]:
    return generate(frozenset(), seed)
