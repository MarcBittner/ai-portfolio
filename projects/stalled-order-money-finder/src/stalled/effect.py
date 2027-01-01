"""The difference between two shares and its 95% range (Newcombe's method, built on Wilson intervals)."""

from math import sqrt

Z = 1.959964


def wilson(k: int, n: int) -> tuple:
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return centre - half, centre + half


def interval(k1: int, n1: int, k2: int, n2: int) -> tuple:
    p1, p2 = k1 / n1, k2 / n2
    (l1, u1), (l2, u2) = wilson(k1, n1), wilson(k2, n2)
    diff = p1 - p2
    return diff, diff - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), diff + sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def verdict(low: float, high: float) -> str:
    if low > 0:
        return "helps"
    if high < 0:
        return "hurts"
    return "cannot tell"
