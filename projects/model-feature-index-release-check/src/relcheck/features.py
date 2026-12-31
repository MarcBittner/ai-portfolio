"""Made-up clinic accounts, a dated feature log, and the two ways to join it to labels."""

import math
import random
from bisect import bisect_right
from functools import lru_cache

NAMES = ("new_clinicians", "procedure_growth", "site_visits", "open_quotes")
TODAY = 360
CUTOFFS = (178, 207, 238, 267)
HORIZON = 60


def _account(rng: random.Random, shift: float) -> dict:
    level = [rng.gauss(0, 1) for _ in NAMES[:3]]
    days, rows = list(range(TODAY + 1)), []
    for _ in days:
        level = [0.985 * v + rng.gauss(0, 0.17) for v in level]
        rows.append([level[0], level[1] + shift, level[2]])
    bought_on = None
    for start in range(CUTOFFS[0], TODAY, 15):
        x = rows[start]
        p = 1 / (1 + math.exp(-(1.1 * x[0] + 0.9 * x[1] + 0.8 * x[2] - 3.3)))
        if rng.random() < p:
            bought_on = start + rng.randrange(1, 15)
            break
    for day in days:
        # A quote is opened as part of buying, so today's value knows the outcome.
        quoted = bought_on is not None and day >= bought_on
        rows[day] = rows[day] + [(3.0 if quoted else 0.0) + rng.gauss(0, 0.4)]
    return {"rows": rows, "bought_on": bought_on}


@lru_cache(maxsize=4)
def accounts(shift: float = 0.0, seed: int = 7) -> tuple:
    rng = random.Random(seed)
    return tuple(_account(rng, shift) for _ in range(700))


def examples(join: str, refresh_days: int, part: str, shift: float = 0.0, seed: int = 7) -> tuple[list, list]:
    """join: 'latest' or 'as_of'. refresh_days > 0 reads what the online store held at the cutoff."""
    pool = accounts(shift, seed)
    pool = pool[:500] if part == "train" else pool[500:]
    xs, ys = [], []
    for cutoff in CUTOFFS:
        for a in pool:
            bought = a["bought_on"]
            if bought is not None and bought <= cutoff:
                continue
            if join == "latest":
                day = TODAY
            elif refresh_days > 1:
                marks = range(0, TODAY + 1, refresh_days)
                day = marks[bisect_right(marks, cutoff) - 1]
            else:
                day = cutoff
            xs.append(a["rows"][day])
            ys.append(int(bought is not None and bought <= cutoff + HORIZON))
    return xs, ys
