"""Invented clip history, with the faults a real export tends to carry."""

from __future__ import annotations

import math
import random

CATEGORIES = {"fails": 0.25, "pets": 0.4, "stunts": 0.1, "home fixes": -0.15, "cooking": -0.3}
FIELDS = ("clip_id", "day", "category", "seconds", "vertical", "followers", "early_shares", "views")


def history(seed: int = 7, n: int = 1600) -> list[dict]:
    r = random.Random(seed)
    rows = []
    for i in range(n):
        cat = r.choice(list(CATEGORIES))
        seconds = r.randint(8, 180)
        vertical = int(r.random() < 0.6)
        followers = int(math.exp(r.gauss(8.0, 1.8))) + 10
        shares = int(math.exp(r.gauss(2.0 + 0.3 * math.log(followers) + CATEGORIES[cat], 1.1)))
        log_views = (
            5.6
            + 0.15 * math.log(followers)
            + 0.62 * math.log1p(shares)
            + CATEGORIES[cat]
            + 0.3 * vertical
            - 0.35 * max(0.0, math.log(seconds / 45))
            + r.gauss(0, 0.55)
        )
        rows.append(
            {
                "clip_id": f"C{i + 1:05d}",
                "day": 1 + i * 540 // n,
                "category": cat,
                "seconds": seconds,
                "vertical": vertical,
                "followers": followers,
                "early_shares": shares,
                "views": int(math.exp(log_views)),
            }
        )
    return _spoil(rows, r)


def _spoil(rows: list[dict], r: random.Random) -> list[dict]:
    picked = r.sample(range(len(rows)), 270)
    for k, i in enumerate(picked):
        row = rows[i]
        if k < 90:
            row["category"] = r.choice([row["category"].title(), row["category"].upper(), row["category"] + " "])
        elif k < 150:
            row["views"] = None
        elif k < 180:
            row["seconds"] = r.choice([0, -1])
    # One feed, which carries stunt clips, reported thousandths as whole views.
    feed = [i for i, row in enumerate(rows) if row["category"] == "stunts" and i not in picked]
    for i in r.sample(feed, 60):
        rows[i]["views"] *= 1000
    copies = [dict(rows[i]) for i in picked[180:]]
    return rows + copies
