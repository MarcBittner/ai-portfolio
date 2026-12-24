"""Numbers from a log that production filled itself.

A save shown with chance p stands for 1/p saves (Horvitz-Thompson). Every result here is one sum over another,
and its error is worked out per person, because the saves of one person are not independent.
"""
from dataclasses import dataclass

import numpy as np

Z = 1.96


@dataclass(frozen=True)
class Estimate:
    value: float
    error: float

    @property
    def low(self) -> float:
        return self.value - Z * self.error

    @property
    def high(self) -> float:
        return self.value + Z * self.error

    def json(self) -> dict:
        return {"value": self.value, "low": self.low, "high": self.high}


def weights(chance: np.ndarray, cap: float | None) -> np.ndarray:
    w = 1 / chance
    return np.minimum(w, cap) if cap else w


def ratio(person: np.ndarray, top: np.ndarray, bottom: np.ndarray) -> Estimate | None:
    """sum(top) / sum(bottom) with the linearised standard error over people."""
    total = float(np.sum(bottom))
    if total <= 0:
        return None
    value = float(np.sum(top)) / total
    left_over = np.bincount(person, top - value * bottom)
    people = len(np.unique(person))
    spread = float((left_over**2).sum()) * people / max(people - 1, 1)
    return Estimate(value, spread**0.5 / total)


def effective_rows(w: np.ndarray) -> float:
    """How many equally weighted rows would be this noisy (Kish)."""
    return float(w.sum() ** 2 / (w**2).sum()) if len(w) else 0.0
