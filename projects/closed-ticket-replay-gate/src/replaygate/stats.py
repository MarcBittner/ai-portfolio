"""Exact tests on counts. Standard library only, so the numbers can be checked by hand."""
from math import comb, exp, lgamma, log


def worst_case(wrong: int, checked: int, doubt: float = 0.05) -> float:
    """Highest error rate that `wrong` of `checked` leaves possible at 95 % confidence (Clopper-Pearson)."""
    if wrong >= checked:
        return 1.0
    head = lgamma(checked + 1)
    ways = [head - lgamma(k + 1) - lgamma(checked - k + 1) for k in range(wrong + 1)]
    low, high = wrong / checked, 1.0
    for _ in range(45):
        mid = (low + high) / 2
        if mid >= 1:
            break
        p, q = log(mid) if mid else -1e9, log(1 - mid)
        seen = sum(exp(w + k * p + (checked - k) * q) for k, w in enumerate(ways))
        low, high = (mid, high) if seen > doubt else (low, mid)
    return high


def tickets_needed(wrong: int, checked: int, limit: float) -> int:
    """How many more tickets without an error bring the worst case under the limit."""
    if worst_case(wrong, checked) <= limit:
        return 0
    low, high = 0, 1
    while worst_case(wrong, checked + high) > limit:
        low, high = high, high * 2
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if worst_case(wrong, checked + mid) > limit else (low, mid)
    return high


def fisher_more(wrong_in: int, inside: int, wrong: int, total: int) -> float:
    """Chance of at least `wrong_in` of the `wrong` tickets falling inside a group of this size by luck alone."""
    top = min(inside, wrong)
    return sum(comb(wrong, k) * comb(total - wrong, inside - k) for k in range(wrong_in, top + 1)) / comb(total, inside)


def at_least(wrong: int, checked: int, rate: float) -> float:
    """Chance of `wrong` or more errors in `checked` tickets if the true error rate were `rate`."""
    return 1 - sum(comb(checked, k) * rate**k * (1 - rate) ** (checked - k) for k in range(wrong))
