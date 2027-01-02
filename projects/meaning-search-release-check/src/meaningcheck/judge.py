"""One search: worse whatever the unlabelled products are, fine whatever they are, or open."""

import math
from itertools import product

GAINS = {"exact": 1.0, "substitute": 0.1, "complement": 0.01, "irrelevant": 0.0}
LIMIT = 0.10
MOST_UNLABELLED = 6
DISCOUNT = [1 / math.log2(i + 2) for i in range(5)]


def dcg(gains):
    return sum(g * d for g, d in zip(gains, DISCOUNT, strict=False))


def judge(old, new, labels):
    unlabelled = [p for p in dict.fromkeys([*new, *old]) if p not in labels]
    known = [GAINS[x] for x in labels.values()]
    # Past the limit the verdict is open anyway; the two extreme labels bound the average.
    many = len(unlabelled) > MOST_UNLABELLED
    levels = (1.0, 0.0) if many else tuple(GAINS.values())
    seen = {"delta": [], "old": [], "new": []}
    for guess in product(levels, repeat=len(unlabelled)):
        gain = {p: GAINS[x] for p, x in labels.items()} | dict(zip(unlabelled, guess, strict=True))
        ideal = dcg(sorted([*known, *guess], reverse=True)[:5])
        before = dcg([gain[p] for p in old]) / ideal if ideal else 0.0
        after = dcg([gain[p] for p in new]) / ideal if ideal else 0.0
        seen["old"].append(before)
        seen["new"].append(after)
        seen["delta"].append(after - before)
    low, high = min(seen["delta"]), max(seen["delta"])
    if many:
        verdict = "unknown"
    elif high < -LIMIT:
        verdict = "worse"
    elif low >= -LIMIT:
        verdict = "fine"
    else:
        verdict = "unknown"
    return {"verdict": verdict, "low": low, "high": high, "unlabelled": unlabelled,
            "old": (min(seen["old"]), max(seen["old"])),
            "new": (min(seen["new"]), max(seen["new"]))}


def overall(rows):
    if any(r["verdict"] == "worse" for r in rows):
        return "stop"
    if any(r["verdict"] == "unknown" for r in rows):
        return "label"
    if sum(r["low"] for r in rows) < -1e-9:
        return "fall"
    return "release"
