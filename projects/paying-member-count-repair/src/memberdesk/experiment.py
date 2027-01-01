"""The rule for the test of the new checkout, fixed before any result was read."""

import math

import numpy as np
from scipy.stats import chisquare, norm

ALPHA = 0.05
POWER = 0.80
BASE_RATE = 0.10
PLANNED_RATE = 0.12
SPLIT_ALPHA = 0.01
WAIT_DAYS = 14
SEED = 4002025
TRIAL_RATE = 0.14
PAY_RATE = 10 / 14
REFUSED_RANGE = (0.005, 0.04)


def planned_size() -> int:
    """Visitors for each version, for a two-sided test of the planned gain."""
    p0, p1 = BASE_RATE, PLANNED_RATE
    mean = (p0 + p1) / 2
    top = norm.ppf(1 - ALPHA / 2) * math.sqrt(2 * mean * (1 - mean)) + norm.ppf(POWER) * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return math.ceil((top / (p1 - p0)) ** 2)


def days_over(first_seen_day: int, read_day: int) -> bool:
    return read_day - first_seen_day >= WAIT_DAYS


def split_check(current: int, new: int) -> dict:
    p = float(chisquare([current, new]).pvalue)
    return {"current": current, "new": new, "p": round(p, 3), "passes": p >= SPLIT_ALPHA}


def verdict(current_yes: int, current_n: int, new_yes: int, new_n: int) -> dict:
    current, new = current_yes / current_n, new_yes / new_n
    pooled = (current_yes + new_yes) / (current_n + new_n)
    spread = math.sqrt(pooled * (1 - pooled) * (1 / current_n + 1 / new_n))
    p = float(2 * norm.sf(abs(new - current) / spread)) if spread else 1.0
    word = "no difference" if p >= ALPHA else "ship" if new > current else "worse"
    lift = round(100 * (new - current) / current) if current else 0
    return {"verdict": word, "lift": lift, "p": round(p, 4), "current_rate": round(100 * current, 1), "new_rate": round(100 * new, 1)}


def four_hundred() -> list[dict]:
    """200 tests where the new checkout brings no more paying members, 200 where it does.
    Drawn as counts of people, not run through the SQL."""
    rng = np.random.default_rng(SEED)
    size = planned_size()
    ships: dict[str, list[bool]] = {"chart": [], "warehouse": [], "source": []}
    for n in range(400):
        current_n = int(rng.binomial(2 * size, 0.5))
        new_n = 2 * size - current_n
        refused = float(rng.uniform(*REFUSED_RANGE))
        arms = []
        for visitors, trial in ((current_n, TRIAL_RATE), (new_n, TRIAL_RATE * (PLANNED_RATE / BASE_RATE if n >= 200 else 1))):
            shares = [trial * PAY_RATE, trial * (1 - PAY_RATE), refused, 1 - trial - refused]
            paid, unpaid, refused_only, _ = (int(x) for x in rng.multinomial(visitors, shares))
            arms.append((paid, paid + unpaid, refused_only))
        (paid_c, trials_c, _), (paid_n, trials_n, refused_n) = arms
        # Only the new checkout sends on the button press, so only its refused cards send a message.
        ships["chart"].append(verdict(trials_c, current_n, trials_n + refused_n, new_n)["verdict"] == "ship")
        paid_result = verdict(paid_c, current_n, paid_n, new_n)["verdict"] == "ship"
        ships["warehouse"].append(paid_result)
        ships["source"].append(paid_result)
    return [{"repair": k, "of": 200, "false_ship": sum(v[:200]), "missed": 200 - sum(v[200:])} for k, v in ships.items()]
