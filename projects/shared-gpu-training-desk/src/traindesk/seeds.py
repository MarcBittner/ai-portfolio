"""Two training setups, several seeds each: is the difference real or noise?"""

from itertools import combinations
from statistics import mean

# Final test accuracy in percent, one number per seed. Made up.
BASE = [88.41, 88.02, 88.77, 87.95, 88.36, 88.60, 88.12, 88.49]
CHANGES = {
    "flips": {"name": "Also flip and shift the pictures", "acc": [89.52, 89.10, 89.71, 89.05, 89.60, 89.33, 89.44, 89.18]},
    "warmup": {"name": "Longer warm-up", "acc": [88.90, 87.99, 88.55, 88.71, 87.84, 88.66, 88.30, 88.21]},
    "smooth": {"name": "Label smoothing", "acc": [88.55, 89.05, 88.21, 88.90, 88.95, 88.40, 88.74, 88.80]},
}
LIMIT = 0.05


def chance(a: list[float], b: list[float]) -> float:
    """Exact permutation test: the share of all ways to split the runs in two that give a gap this large."""
    pool = a + b
    total = sum(pool)
    gap = abs(mean(b) - mean(a))
    splits = list(combinations(range(len(pool)), len(a)))
    hits = 0
    for pick in splits:
        s = sum(pool[i] for i in pick)
        if abs((total - s) / len(b) - s / len(a)) >= gap - 1e-9:
            hits += 1
    return hits / len(splits)


def study(change: str, seeds: int) -> dict:
    a, b = BASE[:seeds], CHANGES[change]["acc"][:seeds]
    gap = mean(b) - mean(a)
    p = chance(a, b)
    # With equal groups the most lopsided split has a mirror image, so this is the smallest chance possible.
    smallest = chance([0.0] * seeds, [1.0] * seeds)
    if smallest >= LIMIT:
        verdict, say = "too_few", f"Too few seeds to tell. With {seeds} seeds no result can pass the bar. Run more."
    elif p < LIMIT:
        verdict, say = "real", f"Real: the change {'helps' if gap > 0 else 'hurts'}."
    else:
        verdict, say = "noise", "Could be noise: seed-to-seed spread explains a gap this size."
    return {"change": change, "name": CHANGES[change]["name"], "seeds": seeds, "base": a, "new": b,
            "base_mean": mean(a), "new_mean": mean(b), "gap": gap, "chance": p, "verdict": verdict, "say": say}
