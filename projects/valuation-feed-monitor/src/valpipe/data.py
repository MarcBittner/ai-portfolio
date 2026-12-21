"""Seeded synthetic closed-sales feed for a regional home-value model."""

import math
import random

HOODS = {"N1": 180.0, "N2": 260.0, "N3": 380.0, "N4": 520.0}
MIX = {"N1": 0.35, "N2": 0.30, "N3": 0.20, "N4": 0.15}


def make(n: int, seed: int, mix: dict | None = None, price_mult: float = 1.0, sqm: bool = False,
         null_beds: float = 0.0, dup: float = 0.0) -> list[dict]:
    rng = random.Random(seed)
    mix = mix or MIX
    names = list(mix)
    rows = []
    for i in range(n):
        hood = rng.choices(names, [mix[k] for k in names])[0]
        sqft = max(450.0, rng.lognormvariate(math.log(1700), 0.32))
        beds = min(6, max(1, round(sqft / 600 + rng.gauss(0, 0.7))))
        age = rng.randint(0, 80)
        cond = rng.uniform(-1, 1)
        price = (HOODS[hood] * sqft * (1 - 0.004 * age) * (1 + 0.03 * (beds - 3)) * (1 + 0.10 * cond)
                 * math.exp(rng.gauss(0, 0.07)) * price_mult)
        rows.append({"id": f"s{seed}-{i}", "hood": hood, "sqft": round(sqft), "beds": beds,
                     "age": age, "cond": round(cond, 2), "list_price": round(price * math.exp(rng.gauss(0, 0.03))),
                     "sale_price": round(price)})
    for r in rows:
        if sqm:
            r["sqft"] = round(r["sqft"] * 0.0929)
        if rng.random() < null_beds:
            r["beds"] = None
    extra = [dict(rng.choice(rows)) for _ in range(round(n * dup))]
    return rows + extra
