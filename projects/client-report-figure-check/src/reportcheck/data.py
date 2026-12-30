"""Made-up shop orders, the same on every run."""

import datetime as dt
import random

END = dt.date(2026, 9, 30)
CHANNELS = {"paid_search": 0.22, "paid_social": 0.13, "email": 0.37, "organic": 0.29}


def sample_csv() -> str:
    rng = random.Random(829)
    rows = []
    for i in range(640):
        holiday = i < 420
        start, span = (dt.date(2025, 11, 1), 60) if holiday else (dt.date(2026, 3, 1), 60)
        first = start + dt.timedelta(days=rng.randint(0, span))
        channel = rng.choice(list(CHANNELS))
        rows.append((f"C{i:04d}", first, rng.randint(25, 160), channel))
        chance = CHANNELS[channel] * (0.8 if holiday else 1.25)
        if rng.random() < chance:
            again = first + dt.timedelta(days=rng.randint(6, 150))
            if again <= END:
                rows.append((f"C{i:04d}", again, rng.randint(20, 190), channel))
    rows.append(("C9999", END, 40, "organic"))
    rows.sort(key=lambda r: (r[1], r[0]))
    return "customer,date,amount,channel\n" + "".join(f"{c},{d.isoformat()},{a},{ch}\n" for c, d, a, ch in rows)
