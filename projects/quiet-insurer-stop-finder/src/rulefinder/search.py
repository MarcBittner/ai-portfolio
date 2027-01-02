"""The search for a start day, the shuffles that test it, and the rule over many looks.

A series is a list of (day, bills, refused), one entry per day, oldest first.
"""

import math
import random

MIN_BEFORE, MIN_AFTER = 8, 5
HOPELESS = 3.0  # below this the shuffles are skipped, only to save time, and the look gets p = 1
SHUFFLES = 9999
ENOUGH = 20  # once this many shuffles are as good, the look cannot pass and more shuffles change nothing
SEED = 20270104
_X = [0.0] + [i * math.log(i) for i in range(1, 30000)]


def stat(k1, n1, k2, n2):
    """Log likelihood ratio of two refusal rates against one. Only a rise counts."""
    if n1 < MIN_BEFORE or n2 < MIN_AFTER or k2 * n1 <= k1 * n2:
        return 0.0
    k, n = k1 + k2, n1 + n2
    return (_X[k1] + _X[n1 - k1] - _X[n1] + _X[k2] + _X[n2 - k2] - _X[n2]) - (_X[k] + _X[n - k] - _X[n])


def splits(series):
    """(stat, day, k1, n1, k2, n2) for every possible start day."""
    total_n, total_k = sum(s[1] for s in series), sum(s[2] for s in series)
    n1 = k1 = 0
    for day, n, k in series:
        yield stat(k1, n1, total_k - k1, total_n - n1), day, k1, n1, total_k - k1, total_n - n1
        n1, k1 = n1 + n, k1 + k


def best(series, within=2.0):
    """The best start day, and the first and last day that explain the bills nearly as well."""
    every = list(splits(series))
    top = max(every, key=lambda s: s[0], default=None)
    if not top or top[0] <= 0:
        return None
    near = [s[1] for s in every if s[0] >= top[0] - within]
    value, day, k1, n1, k2, n2 = top
    return {"stat": value, "day": day, "first": near[0], "last": near[-1], "k1": k1, "n1": n1, "k2": k2, "n2": n2}


def p_value(series, observed, seed, shuffles=SHUFFLES):
    """How often shuffled answers give a split as good, with the whole search repeated each time."""
    if observed < HOPELESS:
        return 1.0
    start = []  # for each bill, the position of the first bill of its day
    for _, n, _k in series:
        start += [len(start)] * n
    total, refused = len(start), sum(s[2] for s in series)
    rng = random.Random(f"{SEED}|{seed}")
    bar = observed - 1e-9
    as_good = done = 0
    everyone = range(total)
    while done < shuffles and as_good < ENOUGH:
        done += 1
        previous = -1
        for before, position in enumerate(sorted(rng.sample(everyone, refused))):
            b = start[position]
            if b == previous:
                continue
            previous = b
            if stat(before, b, refused - before, total - b) >= bar:
                as_good += 1
                break
    return (as_good + 1) / (done + 1)


def benjamini_hochberg(p_values, rate=0.05):
    """The keys that pass when the share of false findings is held at `rate`."""
    ranked = sorted(p_values, key=p_values.get)
    passing = 0
    for rank, key in enumerate(ranked, 1):
        if p_values[key] <= rate * rank / len(ranked):
            passing = rank
    return set(ranked[:passing])
