"""Made-up quarters for the count against the ranking. Written before the chooser; not tuned afterwards."""

import numpy as np

OVERLAPS = ("much", "some", "none")
SEED = 7
QUARTERS = 400
# How many threats the eleven defenses are spread over: fewer threats, more overlap.
SPREAD = {"much": 4, "some": 7, "none": 11}
THREATS = 11
ITEMS = 11


def _result(rng):
    if rng.random() < 0.35:
        return {"seller": int(rng.integers(50, 96))}
    tries = int(rng.integers(20, 101))
    return {"tested": [int(round(tries * rng.uniform(0.2, 0.9))), tries]}


def quarter(number: int) -> dict:
    rng = np.random.default_rng([SEED, number])
    overlap = OVERLAPS[number % len(OVERLAPS)]
    threats = []
    for t in range(THREATS):
        often = float(rng.uniform(0.3, 4.0))
        loss = float(rng.uniform(0.05, 0.6))
        threats.append({
            "id": f"t{t}", "name": f"threat {t}", "carrier": "nobody",
            "per_year": [round(often * 0.5, 3), round(often * 1.5, 3)],
            "loss": [round(loss * 0.5, 3), round(loss * 1.8, 3)],
            "never_zero": False,
        })
    if overlap == "none":
        targets = [int(i) for i in rng.permutation(THREATS)]
    else:
        pool = rng.permutation(THREATS)[: SPREAD[overlap]]
        targets = [int(pool[i % len(pool)]) for i in range(ITEMS)]
    items = []
    for i, t in enumerate(targets):
        # Steps and kinds repeat, so some defenses sit at the same step and read the same thing.
        effect = {"threat": f"t{t}", "step": int(rng.integers(1, 3)), "kind": f"kind{int(rng.integers(1, 3))}",
                  "stops": _result(rng)}
        items.append({"id": f"i{i}", "name": f"item {i}", "weeks": int(rng.integers(1, 10)), "type": "build",
                      "effects": [effect]})
    if rng.random() < 0.5:
        first, second = (int(i) for i in rng.choice(ITEMS, 2, replace=False))
        items[second]["needs"] = items[first]["id"]
    return {
        "weeks_available": 24, "draws": 2000, "seed": 1000 + number, "close_limit": 0.1,
        "overlap": overlap, "threats": threats, "today": [], "items": items,
    }
