import math
import random


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def kappa(a: list[int], b: list[int]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pe = sum((a.count(v) / n) * (b.count(v) / n) for v in (0, 1))
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 4)


def paired_diff_ci(base: list[int], cand: list[int], iters: int = 2000, seed: int = 1) -> tuple[float, float, float]:
    """Mean per-case difference (candidate - baseline) with a 95% paired bootstrap interval."""
    diffs = [c - b for b, c in zip(base, cand, strict=True)]
    if not diffs:
        return (0.0, 0.0, 0.0)
    r = random.Random(seed)
    n = len(diffs)
    means = sorted(sum(diffs[r.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return (round(sum(diffs) / n, 4), round(means[int(0.025 * iters)], 4), round(means[int(0.975 * iters)], 4))
