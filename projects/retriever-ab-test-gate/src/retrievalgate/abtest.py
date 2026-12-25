"""The A/B test that settles it. Only this module reads what the invented people would truly save."""
from functools import lru_cache

import numpy as np

from . import feed
from .estimate import Estimate, Z


@lru_cache(maxsize=1)
def truth() -> dict:
    return dict(np.load(feed.DATA / "truth.npz"))


@lru_cache(maxsize=40)
def chances(run: str, beside: bool, depth: int) -> np.ndarray:
    """True chance of a save for each person and slot."""
    slots, t = feed.serve(run, beside, depth)[1], truth()
    logit = -7.2 + 6.0 * np.einsum("pd,pkd->pk", t["person"], t["post"][slots]) + 0.45 * t["quality"][slots]
    return 1 / (1 + np.exp(-logit))


def endless(run: str, beside: bool, depth: int) -> float:
    """The lift that a test without end would find."""
    return float(chances(run, beside, depth).sum() / chances("production", False, depth).sum() - 1)


def people_per_arm(control: np.ndarray, days: int, smallest: float) -> int:
    """For 80 % power at the 5 % level, from how much people differ in saves over the test."""
    mean = control.sum(1) * days
    spread = mean.var() + (control * (1 - control)).sum(1).mean() * days
    return int(np.ceil(2 * (Z + 0.8416) ** 2 * spread / (smallest * mean.mean()) ** 2))


MOST_PEOPLE = 40_000


def run_test(run: str, beside: bool, depth: int, smallest: float, seed: int, days: int = 14) -> dict:
    now, new = chances("production", False, depth), chances(run, beside, depth)
    needed = max(people_per_arm(now, days, smallest), 1000)
    size = min(needed, MOST_PEOPLE)
    rng = np.random.default_rng(seed)
    # Every test person has the taste of one of the sample people, and opens the page once a day.
    a, b = (rng.binomial(days, arm[rng.integers(0, len(arm), size)]).sum(1) for arm in (now, new))
    mean_a, mean_b = a.mean(), b.mean()
    lift = mean_b / mean_a - 1
    error = (b.var(ddof=1) / size + (mean_b / mean_a) ** 2 * a.var(ddof=1) / size) ** 0.5 / mean_a
    return {"people": size, "needed": needed, "smallest": smallest, "days": days,
            "control": float(mean_a / days), "variant": float(mean_b / days),
            "lift": Estimate(float(lift), float(error)), "endless": endless(run, beside, depth), "seed": seed}
