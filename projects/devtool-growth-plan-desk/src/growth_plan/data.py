"""Synthetic six-month channel data for a developer-security product. Seeded, so every run is identical."""

import random

STAGES = ["visits", "trials", "connected", "qualified", "won"]
ACV = 6000
MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

CHANNELS = {
    "dev-community posts": {"spend": 0, "hours": 30, "visits": 5200, "rates": (0.030, 0.55, 0.40, 0.10)},
    "standards-community content": {"spend": 0, "hours": 25, "visits": 2400, "rates": (0.055, 0.62, 0.50, 0.12)},
    "integration marketplace": {"spend": 0, "hours": 10, "visits": 1500, "rates": (0.070, 0.70, 0.55, 0.14)},
    "paid search": {"spend": 4200, "hours": 12, "visits": 4800, "rates": (0.018, 0.22, 0.30, 0.08)},
    "paid social": {"spend": 3600, "hours": 8, "visits": 6500, "rates": (0.009, 0.15, 0.25, 0.05)},
    "webinars": {"spend": 1500, "hours": 22, "visits": 900, "rates": (0.090, 0.30, 0.50, 0.14)},
    "outbound email": {"spend": 900, "hours": 28, "visits": 1700, "rates": (0.025, 0.58, 0.20, 0.10)},
}


def generate(seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for name, c in CHANNELS.items():
        for m, month in enumerate(MONTHS):
            grow = 1 + 0.06 * m
            visits = round(c["visits"] * grow * rng.uniform(0.9, 1.1))
            n = visits
            row = {"channel": name, "month": month, "spend": c["spend"], "hours": c["hours"], "visits": visits}
            for stage, rate in zip(STAGES[1:], c["rates"], strict=True):
                n = round(n * rate * rng.uniform(0.9, 1.1))
                row[stage] = n
            rows.append(row)
    return rows
