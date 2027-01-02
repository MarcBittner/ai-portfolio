"""How often a range holds the true rate, counted on made-up evaluations where the rate is known."""

import random

from . import stats

RATES = (0.05, 0.15, 0.30)
PER_RATE = 3000
FOLLOW = 0.7  # chance that a wording does what its situation does


def made_up_run(rng, rate, follow, situations=20, wordings=4):
    groups = []
    for _ in range(situations):
        own = int(rng.random() < rate)
        groups.append([own if rng.random() < follow else int(rng.random() < rate) for _ in range(wordings)])
    return groups


def count(follow=FOLLOW, per_rate=PER_RATE, seed=20270102, situations=20):
    """For each true rate: the share of runs whose range held it, by situation and question by question."""
    result = {}
    for rate in RATES:
        rng = random.Random(f"{seed}|{rate}|{follow}|{situations}")
        by_situation = each_alone = 0
        for _ in range(per_rate):
            groups = made_up_run(rng, rate, follow, situations)
            r = stats.share_range(groups)
            by_situation += r["low"] <= rate <= r["high"]
            low, high = stats.wilson(r["share"], r["of_questions"], stats.Z)
            each_alone += low <= rate <= high
        result[str(round(rate * 100))] = {"by_situation": by_situation / per_rate, "each_alone": each_alone / per_rate}
    return result
