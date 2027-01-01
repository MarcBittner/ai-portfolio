"""Conservation of mass: the same amount per minute, drawn faster, makes a thinner wall."""
import math


def area(outer_mm: float, wall_mm: float) -> float:
    return math.pi * (outer_mm - wall_mm) * wall_mm


def wall_from(outer_mm: float, amount: float, speed: float) -> float:
    """The wall whose cross-section times `speed` equals `amount` (sq mm x m/min)."""
    radius = outer_mm / 2
    return radius - math.sqrt(radius * radius - amount / speed / math.pi)
