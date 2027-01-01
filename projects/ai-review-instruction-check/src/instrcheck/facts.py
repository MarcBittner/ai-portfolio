"""What is measured once for the whole set, against the known truth. Never part of an answer."""

import random
from functools import lru_cache

from . import corpus, draws, reader, stats, wordings

DRAWS = 1000


def _truth(data, wording, read):
    return {name: (len(numbers), sum(read[no].rel for no in numbers))
            for name, numbers in draws.split(data, wording).items()}


def _share_found(data, read, sample, strata, wording):
    """Share found by `wording`, estimated from a sample drawn over the parts of `strata`."""
    hit = total = 0.0
    chosen = set(sample)
    for numbers in strata.values():
        drawn = [no for no in numbers if no in chosen]
        if not drawn:
            continue
        weight = len(numbers) / len(drawn)
        for no in drawn:
            if read[no].rel:
                a = data.answer(wording, no)
                total += weight
                hit += weight * bool(a and a["relevant"])
    return hit / total if total else 0.0


@lru_cache(maxsize=1)
def measured():
    data = corpus.load()
    read = reader.read(list(data.mails))
    rng = random.Random(2027)
    per = {}
    for key in wordings.WORDINGS:
        truth = _truth(data, key, read)
        relevant = sum(good for _, good in truth.values())
        marked, good = truth["marked"]
        per[key] = {"held": stats.coverage(truth, DRAWS, rng),
                    "true_found": round(100 * good / relevant),
                    "true_wrong": round(100 * (marked - good) / marked) if marked else 0}
    old_parts = draws.split(data, "first")
    new_parts = draws.split(data, "explained")
    old = new = 0.0
    for _ in range(DRAWS):
        a = draws.draw(old_parts, rng.randrange(10**9))
        b = draws.draw(new_parts, rng.randrange(10**9))
        old += _share_found(data, read, a, old_parts, "explained")
        new += _share_found(data, read, b, new_parts, "explained")
    return {"draws": DRAWS, "per": per,
            "old": round(100 * old / DRAWS, 1), "new": round(100 * new / DRAWS, 1)}
