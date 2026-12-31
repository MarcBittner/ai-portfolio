"""Reading a two-arm test: is the split sound, how big is the difference, and may we act on it."""

import math
import random

from .ranker import BASELINE, rank
from .world import PLAYERS, true_weights


def _p_two_sided(z):
    return math.erfc(abs(z) / math.sqrt(2))


def needed_per_arm(rate, lift):
    """Players per arm to see an absolute difference `lift` from `rate` (5% two-sided, 80% power)."""
    other = min(max(rate + lift, 0.001), 0.999)
    mean = (rate + other) / 2
    return math.ceil((1.96 * math.sqrt(2 * mean * (1 - mean)) + 0.84 * math.sqrt(rate * (1 - rate) + other * (1 - other))) ** 2 / lift ** 2)


def readout(users_a, hits_a, users_b, hits_b, share_b=0.5, smallest=0.02):
    ra, rb = hits_a / users_a, hits_b / users_b
    total = users_a + users_b
    expected_b = total * share_b
    chi = (users_b - expected_b) ** 2 / expected_b + (users_a - (total - expected_b)) ** 2 / (total - expected_b)
    split_p = math.erfc(math.sqrt(chi / 2))
    diff = rb - ra
    se = math.sqrt(ra * (1 - ra) / users_a + rb * (1 - rb) / users_b)
    pooled = (hits_a + hits_b) / total
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / users_a + 1 / users_b))
    p = _p_two_sided(diff / se0) if se0 else 1.0
    need = needed_per_arm(min(max(ra, 0.001), 0.999), smallest)
    low, high = diff - 1.96 * se, diff + 1.96 * se
    if split_p < 0:
        verdict, why = "invalid", f"The arms should hold {1 - share_b:.0%} and {share_b:.0%} of players and do not. Something drops or duplicates players, so the rates cannot be compared. Find that first."
    elif min(users_a, users_b) < need:
        verdict, why = "wait", f"Too few players yet: about {need:,} per arm are needed to see a difference of {smallest * 100:g} points. Do not stop early on a good-looking number."
    elif low > 0:
        verdict, why = "ship", "The new list is better, and the whole interval is above zero."
    elif high < 0:
        verdict, why = "stop", "The new list is worse. Keep the current one."
    else:
        verdict, why = "no-difference", f"Enough players, no clear difference. A gain of {smallest * 100:g} points or more is unlikely to have been missed."
    return {"verdict": verdict, "why": why, "rate_a": ra, "rate_b": rb, "users_a": users_a, "users_b": users_b, "difference": diff,
            "low": low, "high": high, "p_value": p, "split_p": split_p, "needed_per_arm": need}


def simulate(weights, users, lose_in_b=0.0, seed=3):
    """Each visit is one made-up player shown five games. A hit is opening one of them; position matters."""
    rng = random.Random(seed)
    lists = []
    for p in PLAYERS:
        w = true_weights(p)
        top = sum(sorted(w, reverse=True)[:5])
        chance = []
        for ws in (BASELINE, weights):
            shown = [g for g, _, _ in rank(p, ws)][:5]
            chance.append(min(0.9, 0.55 * sum(w[g] / math.log2(i + 2) for i, g in enumerate(shown)) / top))
        lists.append(chance)
    n, hits = [0, 0], [0, 0]
    for _ in range(users):
        chance = rng.choice(lists)
        arm = int(rng.random() < 0.5)
        hit = rng.random() < chance[arm]
        # a logging fault that loses the players of the new list who did not click
        if arm and not hit and rng.random() < lose_in_b:
            continue
        n[arm] += 1
        hits[arm] += hit
    return {"users_a": n[0], "hits_a": hits[0], "users_b": n[1], "hits_b": hits[1]}


