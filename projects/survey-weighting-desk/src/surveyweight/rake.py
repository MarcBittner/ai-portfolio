"""Raking (iterative proportional fitting) holding every weight between 1/cap and cap."""

import math
from dataclasses import dataclass


@dataclass
class Raked:
    weights: list[float]
    iterations: int
    max_gap: float
    design_effect: float
    effective_n: float


def _shares(rows, weights, variable):
    totals: dict[str, float] = {}
    for row, w in zip(rows, weights):
        totals[row[variable]] = totals.get(row[variable], 0.0) + w
    whole = math.fsum(weights)
    return {level: t / whole for level, t in totals.items()}


def _largest_gap(rows, weights, targets):
    gaps = [0.0]
    for variable, wanted in targets.items():
        have = _shares(rows, weights, variable)
        gaps += [abs(have.get(level, 0.0) - share) for level, share in wanted.items()]
    return max(gaps)


def _normalise(weights):
    mean = math.fsum(weights) / len(weights)
    return [w / mean for w in weights]


def _bound(weights, cap):
    for _ in range(50):
        weights = [min(max(w, 1 / cap), cap) for w in _normalise(weights)]
        if abs(math.fsum(weights) / len(weights) - 1) < 1e-9:
            break
    return weights


def rake(rows: list[dict], targets: dict[str, dict[str, float]], cap: float, max_iterations: int = 100,
         tolerance: float = 0.0005) -> Raked:
    if not rows:
        raise ValueError("no respondents")
    if cap < 1:
        raise ValueError("the cap must be at least 1")
    weights = [1.0] * len(rows)
    iterations = 0
    while targets and iterations < max_iterations:
        iterations += 1
        for variable, wanted in targets.items():
            have = _shares(rows, weights, variable)
            weights = [w * wanted[r[variable]] / have[r[variable]] for r, w in zip(rows, weights)]
        weights = _bound(weights, cap)
        if _largest_gap(rows, weights, targets) <= tolerance:
            break
    total = math.fsum(weights)
    design_effect = len(rows) * math.fsum(w * w for w in weights) / (total * total)
    return Raked(weights, iterations, _largest_gap(rows, weights, targets), design_effect,
                 len(rows) / design_effect)


def margin_of_error(share: float, effective_n: float) -> float:
    return 1.96 * math.sqrt(max(share * (1 - share), 0.0) / effective_n)
