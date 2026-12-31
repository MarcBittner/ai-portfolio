"""Erlang B: the chance that a new call finds every line busy."""

from functools import cache


def blocking(erlangs: float, lines: int) -> float:
    if erlangs <= 0:
        return 0.0
    b = 1.0
    for n in range(1, lines + 1):
        b = erlangs * b / (n + erlangs * b)
    return b


@cache
def max_load(lines: int, target: float) -> float:
    """The most erlangs that many lines carry without turning away more than `target` of the calls."""
    lo, hi = 0.0, lines * 2.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if blocking(mid, lines) <= target else (lo, mid)
    return lo


def lines_needed(erlangs: float, target: float) -> int:
    """The fewest lines that turn away no more than `target` of the calls."""
    b, n = 1.0 if erlangs > 0 else 0.0, 0
    while b > target:
        n += 1
        b = erlangs * b / (n + erlangs * b)
    return n
