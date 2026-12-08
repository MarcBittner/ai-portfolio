"""Offline experiment on synthetic consumers: does learning channel and timing beat a fixed schedule?

The 'truth' differs from the prior history in two cells, so a policy that only trusts history loses ground
and a policy that keeps learning recovers it. Everything is seeded and says so on screen.
"""

import math
import random

from . import policy
from .decide import SEG_CHANNEL_SLOT_RATES, history

SEGMENTS = ("early", "mid", "late")
ARMS = [(c, s) for c in policy.CHANNELS for s in policy.SLOTS]
SHIFTS = {("late", "sms", "evening"): 0.24, ("mid", "call", "evening"): 0.10, ("early", "sms", "evening"): 0.30}


def truth(seg: str, ch: str, slot: str) -> float:
    base = SEG_CHANNEL_SLOT_RATES[seg][ch][list(policy.SLOTS).index(slot)]
    return SHIFTS.get((seg, ch, slot), base)


def run(contacts: int = 6000, seed: int = 11) -> dict:
    results = {}
    for name in ("fixed_email_midday", "history_greedy", "thompson"):
        r = random.Random(seed)
        post = {(seg, a): list(history(seg, *a)) for seg in SEGMENTS for a in ARMS}
        post = {k: [1 + v[0], 1 + v[1] - v[0]] for k, v in post.items()}
        wins = {seg: 0 for seg in SEGMENTS}
        n = {seg: 0 for seg in SEGMENTS}
        for i in range(contacts):
            seg = SEGMENTS[i % 3]
            if name == "fixed_email_midday":
                arm = ("email", "midday")
            elif name == "history_greedy":
                arm = max(ARMS, key=lambda a: post[(seg, a)][0] / sum(post[(seg, a)]) )
            else:
                arm = max(ARMS, key=lambda a: r.betavariate(*post[(seg, a)]))
            hit = r.random() < truth(seg, *arm)
            wins[seg] += hit
            n[seg] += 1
            if name == "thompson":
                post[(seg, arm)][0 if hit else 1] += 1
        results[name] = {"rate": round(math.fsum(wins.values()) / contacts, 4),
                         "by_segment": {s: round(wins[s] / n[s], 4) for s in SEGMENTS}}
    best = math.fsum(max(truth(s, *a) for a in ARMS) for s in SEGMENTS) / 3
    results["oracle_best_possible"] = {"rate": round(best, 4)}
    return {"contacts": contacts, "seed": seed, "results": results,
            "note": "Synthetic consumers with assumed true rates; shows the mechanism, not a measured lift on real accounts."}
