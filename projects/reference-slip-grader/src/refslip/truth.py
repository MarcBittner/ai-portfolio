"""The right label of each cup, from the recipe without noise.

The grader may not import this: it would be marking its own homework.
"""

from .layout import KNOWN, LIMIT, NOISE, NOW, REFERENCE_STRENGTH, UNKNOWN_POSITIONS, signal
from .recipe import Recipe

# The scatter of one reading, in strength units, at the limit.
NOISE_STRENGTH = NOISE * signal(LIMIT) / (signal(1) - signal(0))


def _line(points):
    n = len(points)
    mx = sum(x for x, _ in points) / n
    my = sum(y for _, y in points) / n
    slope = sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _ in points)
    return slope, my - slope * mx


def values(recipe: Recipe) -> dict:
    """position -> (strength as read, strength divided by the reference), noise free."""
    instrument = recipe.cause == "instrument"

    def read(p):
        return signal(recipe.strength(p)) * (recipe.fall(p) if instrument else 1.0)

    plain = _line([(s, read(p)) for p, s in KNOWN.items()])
    divided = _line([(s, read(p) / recipe.fall(p)) for p, s in KNOWN.items()])
    return {
        p: ((read(p) - plain[1]) / plain[0], (read(p) / recipe.fall(p) - divided[1]) / divided[0])
        for p in UNKNOWN_POSITIONS
    }


def labels(recipe: Recipe) -> dict:
    """position -> "above", "below" or "open"."""
    out = {}
    for p, pair in values(recipe).items():
        over = [v > LIMIT for v in pair]
        out[p] = "above" if all(over) else "open" if any(over) else "below"
    return out


def near(recipe: Recipe) -> dict:
    """Cups that the noise could push across the limit: position -> how many of the two values."""
    out = {}
    for p, pair in values(recipe).items():
        close = sum(abs(v - LIMIT) <= NOISE_STRENGTH for v in pair)
        if close:
            out[p] = close
    return out


def unfair(recipe: Recipe) -> bool:
    """Two careful experts could differ: a cup that depends on the explanation is on the limit."""
    place = labels(recipe)
    return any(place[p] == "open" for p in near(recipe))


def moves(recipe: Recipe, cup: int) -> float:
    """How far apart the two explanations put a second reading of this cup now, as a share."""
    return abs(1 - recipe.fall(NOW) / recipe.fall(cup))


__all__ = ["NOISE_STRENGTH", "REFERENCE_STRENGTH", "labels", "moves", "near", "unfair", "values"]
