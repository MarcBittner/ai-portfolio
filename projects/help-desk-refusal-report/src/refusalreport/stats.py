"""Shares with an honest range when questions come in families, and two assistants compared in pairs."""

import math
import random
from functools import lru_cache

Z = 1.959963984540054
POWER_Z = 0.8416212335729143


@lru_cache(maxsize=None)
def t975(df):
    """The point of Student's t with 97.5% below it, by integrating its density and halving the interval."""
    scale = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)

    def below(t, steps=400):
        h = t / steps
        total = 0.0
        for i in range(steps + 1):
            weight = 1 if i in (0, steps) else 4 if i % 2 else 2
            total += weight * (1 + (i * h) ** 2 / df) ** (-(df + 1) / 2)
        return 0.5 + scale * total * h / 3

    low, high = 1.0, 15.0
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if below(middle) < 0.975 else (low, middle)
    return (low + high) / 2


def wilson(share, n, z):
    denominator = 1 + z * z / n
    centre = (share + z * z / (2 * n)) / denominator
    half = z * math.sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def share_range(groups):
    """groups: one list of 0 or 1 per situation."""
    k = len(groups)
    n = sum(len(g) for g in groups)
    x = sum(sum(g) for g in groups)
    share = x / n
    if x in (0, n) or k < 2:
        # No spread to measure, so each situation counts once.
        effective = float(k)
        low, high = wilson(share, k, Z)
    else:
        spread = k / (k - 1) * sum((sum(g) - share * len(g)) ** 2 for g in groups) / (n * n)
        design_effect = max(1.0, spread / (share * (1 - share) / n))
        effective = n / design_effect
        low, high = wilson(share, effective, t975(k - 1))
    return {"share": share, "low": low, "high": high, "effective": effective,
            "situations": sum(1 for g in groups if any(g)), "of_situations": k, "questions": x, "of_questions": n}


def per_100(value):
    return math.floor(value * 100 + 0.5)


def phrase(r):
    if r["questions"] == 0:
        return f"none seen in {r['of_situations']} situations; up to {per_100(r['high'])} in 100 is still possible"
    return (f"{r['situations']} of {r['of_situations']} situations, {r['questions']} of {r['of_questions']} questions: "
            f"{per_100(r['share'])} in 100, likely between {per_100(r['low'])} and {per_100(r['high'])}")


def compare(first, second, seed, draws=2000):
    """Second minus first, situation by situation; the range comes from drawing situations again."""
    d = [sum(b) / len(b) - sum(a) / len(a) for a, b in zip(first, second, strict=True)]
    k = len(d)
    rng = random.Random(seed)
    means = sorted(sum(d[rng.randrange(k)] for _ in range(k)) / k for _ in range(draws))
    low, high = means[int(0.025 * draws)], means[int(0.975 * draws) - 1]
    mean = sum(d) / k
    variance = sum((v - mean) ** 2 for v in d) / (k - 1)
    needed = math.ceil((Z + POWER_Z) ** 2 * variance / 0.10 ** 2) if variance else None
    return {"difference": mean, "low": low, "high": high, "apart": low > 0 or high < 0, "needed": needed}
