"""Makes up plates. The grader never imports this module: it sees only readings."""

import random
from dataclasses import dataclass, replace

from .layout import CUPS, KNOWN, REFERENCE_POSITIONS, REFERENCE_STRENGTH, UNKNOWN_POSITIONS, signal

SHAPES = ("even", "half", "step", "none")
SIZES = (0.06, 0.12, 0.18)


@dataclass(frozen=True)
class Recipe:
    seed: int
    strengths: dict
    shape: str = "even"
    size: float = 0.18
    cause: str = "reference"  # or "instrument"
    step_at: int = 48

    def fall(self, t: float) -> float:
        """Share of the first reading that is left at moment t (cup position)."""
        if self.shape == "even":
            return 1 - self.size * (t - 1) / (CUPS - 1)
        if self.shape == "half":
            half = CUPS / 2
            return 1 - self.size * max(0.0, t - half) / (CUPS - half)
        if self.shape == "step":
            return 1 - self.size if t >= self.step_at else 1.0
        return 1.0

    def strength(self, position: int) -> float:
        if position in REFERENCE_POSITIONS:
            return REFERENCE_STRENGTH
        return KNOWN.get(position, self.strengths.get(position))

    def holding(self) -> "Recipe":
        """The same cups and the same noise, read with a reference that holds."""
        return replace(self, shape="none")


def readings(recipe: Recipe, noise: float) -> dict:
    rng = random.Random(recipe.seed)
    out = {}
    for p in range(1, CUPS + 1):
        scatter = 1 + noise * rng.gauss(0, 1)
        fallen = recipe.cause == "instrument" or p in REFERENCE_POSITIONS
        out[p] = signal(recipe.strength(p)) * (recipe.fall(p) if fallen else 1.0) * scatter
    return out


def csv_text(values: dict) -> str:
    lines = ["position,kind,strength,reading"]
    for p in range(1, CUPS + 1):
        if p in REFERENCE_POSITIONS:
            kind, known = "reference", f"{REFERENCE_STRENGTH:g}"
        elif p in KNOWN:
            kind, known = "known", f"{KNOWN[p]:g}"
        else:
            kind, known = "unknown", ""
        lines.append(f"{p},{kind},{known},{values[p]:.4f}")
    return "\n".join(lines) + "\n"


# The plate on the page. Four early cups above the limit either way, three late ones that depend
# on the explanation, everything else clearly below.
PAGE_EARLY = {11: 53.6, 17: 54.3, 22: 53.6, 29: 53.4}
PAGE_LATE = {87: 45.7, 91: 47.0, 94: 45.4}
PAGE_SEED = 20


def page_recipe() -> Recipe:
    rng = random.Random(PAGE_SEED + 1)
    strengths = {p: round(rng.uniform(8, 36), 1) for p in UNKNOWN_POSITIONS}
    strengths.update(PAGE_EARLY)
    strengths.update(PAGE_LATE)
    return Recipe(seed=PAGE_SEED, strengths=strengths, shape="even", size=0.18, cause="reference")


def random_recipe(seed: int) -> Recipe:
    rng = random.Random(f"plate-{seed}")
    positions = list(UNKNOWN_POSITIONS)
    rng.shuffle(positions)
    high, near = rng.randint(2, 6), rng.randint(3, 9)
    strengths = {}
    for i, p in enumerate(positions):
        low, top = (53, 75) if i < high else (43, 57) if i < high + near else (5, 43)
        strengths[p] = round(rng.uniform(low, top), 1)
    return Recipe(
        seed=seed,
        strengths=strengths,
        shape=rng.choice(SHAPES),
        size=rng.choice(SIZES),
        cause=rng.choice(("instrument", "reference")),
        step_at=rng.randint(25, 72),
    )
