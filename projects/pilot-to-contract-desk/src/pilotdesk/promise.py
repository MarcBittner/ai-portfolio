"""What a pilot allows a firm to sign.

A pilot average answers for the pilot's own mix of cases. The contract runs on the client's mix. So each kind of case is counted
apart and weighed by the client's volumes. Half of the cases choose the design, the other half measure it, because a threshold
that was picked on the same cases it is measured on looks better than it is. A signed number is the one that holds in 9 of 10
worlds the measured half still allows.
"""
from dataclasses import dataclass

import numpy as np

from .tables import Case, Kind

THRESHOLDS = (0.0, 0.5, 0.6, 0.7, 0.8, 0.9)
DRAWS = 20_000
UNSURE = 0.1
Z = 1.2816  # one side, 9 in 10


@dataclass(frozen=True)
class Choice:
    design: str | None  # None: people do these cases
    threshold: float = 0.0  # below this confidence a person takes the case over


@dataclass(frozen=True)
class Terms:
    bar: float  # share of the cases handled alone that must be right
    person_hour: float
    credit: float  # paid back for a month under the bar


@dataclass(frozen=True)
class Option:
    choice: Choice
    alone: float
    right: float
    var: float
    cost: float

    def value(self, k: Kind, t: Terms) -> float:
        return k.monthly * (self.alone * (k.minutes * t.person_hour / 60 - (1 - self.right) * k.wrong_cost) - self.cost)


@dataclass(frozen=True)
class Verdict:
    right: float | None
    right_floor: float | None
    alone: float
    alone_floor: float
    miss: float
    saving: float


def half_of(cases: list[Case]) -> dict[tuple[str, str], int]:
    """0 for the half that chooses, 1 for the half that measures. Dealt in turn within each kind, by case and not by run."""
    halves: dict[tuple[str, str], int] = {}
    seen: dict[str, int] = {}
    for c in cases:
        if (c.kind, c.id) not in halves:
            halves[c.kind, c.id] = seen.get(c.kind, 0) % 2
            seen[c.kind] = seen.get(c.kind, 0) + 1
    return halves


def counted(cases: list[Case], choice: Choice) -> tuple[int, int, int]:
    """Right alone, wrong alone, handed to a person."""
    if choice.design is None:
        return 0, 0, len({c.id for c in cases})
    mine = [c for c in cases if c.design == choice.design]
    alone = [c for c in mine if c.confidence >= choice.threshold]
    right = sum(c.right for c in alone)
    return right, len(alone) - right, len(mine) - len(alone)


def pilot_average(cases: list[Case], design: str) -> float:
    mine = [c.right for c in cases if c.design == design]
    return sum(mine) / len(mine) if mine else 0.0


def _run_cost(cases: list[Case], design: str | None) -> float:
    mine = [c.cost for c in cases if c.design == design]
    return sum(mine) / len(mine) if mine else 0.0


def _draw(rng: np.random.Generator, choice: Choice, n: tuple[float, float, float]) -> tuple[np.ndarray, np.ndarray]:
    """Shares handled alone, and right among those, that the counts still allow. One hit and one miss are added to each."""
    right, wrong, person = n
    if choice.design is None:
        return np.zeros(DRAWS), np.ones(DRAWS)
    p = rng.beta(right + 1, wrong + 1, DRAWS)
    a = np.ones(DRAWS) if choice.threshold == 0 else rng.beta(right + wrong + 1, person + 1, DRAWS)
    return a, p


def judge(cases: list[Case], kinds: list[Kind], plan: dict[str, Choice], t: Terms, more: dict[str, int] | None = None) -> Verdict:
    """Measures a plan on these cases, at the client's mix. `more` adds cases that turn out like the ones there are."""
    rng = np.random.default_rng(7)
    auto, good, saving = np.zeros(DRAWS), np.zeros(DRAWS), 0.0
    total = sum(k.monthly for k in kinds)
    for k in kinds:
        choice, mine = plan[k.name], [c for c in cases if c.kind == k.name]
        n = counted(mine, choice)
        if more and more.get(k.name) and sum(n):
            grow = 1 + more[k.name] / sum(n)
            n = tuple(x * grow for x in n)
        a, p = _draw(rng, choice, n)
        auto += k.monthly * a
        good += k.monthly * a * p
        if choice.design is not None:
            saving += Option(choice, float(a.mean()), float((a * p).mean() / a.mean()), 0, _run_cost(mine, choice.design)).value(k, t)
    if not auto.any():
        return Verdict(None, None, 0.0, 0.0, 0.0, 0.0)
    right = good / auto
    return Verdict(float(good.mean() / auto.mean()), float(np.quantile(right, UNSURE)), float(auto.mean() / total),
                   float(np.quantile(auto, UNSURE) / total), float((right < t.bar).mean()), saving)


def options(cases: list[Case], k: Kind, forced: bool) -> list[Option]:
    """Each way to handle one kind of case. A forced kind may not go to a person at all."""
    mine = [c for c in cases if c.kind == k.name]
    out = [] if forced else [Option(Choice(None), 0.0, 1.0, 0.0, 0.0)]
    for design in dict.fromkeys(c.design for c in mine):
        cost = _run_cost(mine, design)
        for threshold in THRESHOLDS[:1] if forced else THRESHOLDS:
            right, wrong, person = counted(mine, Choice(design, threshold))
            if right + wrong == 0:
                continue
            a, b = right + 1, wrong + 1
            alone = 1.0 if threshold == 0 else (right + wrong + 1) / (right + wrong + person + 2)
            out.append(Option(Choice(design, threshold), alone, a / (a + b), a * b / ((a + b) ** 2 * (a + b + 1)), cost))
    return out


def search(cases: list[Case], kinds: list[Kind], t: Terms, forced: set[str]) -> dict[str, Choice] | None:
    """The plan that saves most among those whose floor clears the bar on these cases. None when no plan does."""
    sets = []
    for k in kinds:
        found = options(cases, k, k.name in forced)
        # An option that is worth less, is right less often, does no more alone and is no surer can never be part of the best plan.
        sets.append([o for o in found if not any(_beats(p, o, k, t) for p in found)])
        if not sets[-1]:
            return None
    # Partial plans: value, weight handled alone, weight handled right, spread.
    state = np.zeros((1, 4))
    trail: list[np.ndarray] = []
    for k, found in zip(kinds, sets, strict=True):
        step = np.array([[o.value(k, t), k.monthly * o.alone, k.monthly * o.alone * o.right, (k.monthly * o.alone) ** 2 * o.var] for o in found])
        grown = (state[:, None, :] + step[None, :, :]).reshape(-1, 4)
        came = np.stack(np.divmod(np.arange(len(grown)), len(found)), axis=1)
        keep = _undominated(grown, t.bar)
        state = grown[keep]
        trail.append(came[keep])
    slack = state[:, 2] - t.bar * state[:, 1] - Z * np.sqrt(state[:, 3])
    fine = np.flatnonzero((slack >= -1e-9) | (state[:, 1] == 0))
    if not len(fine):
        return None
    at = int(fine[np.argmax(state[fine, 0])])
    plan: dict[str, Choice] = {}
    for i in range(len(kinds) - 1, -1, -1):
        before, option = trail[i][at]
        plan[kinds[i].name] = sets[i][option].choice
        at = int(before)
    return {k.name: plan[k.name] for k in kinds}


def _margin(o: Option, k: Kind, t: Terms) -> tuple[float, float, float]:
    w = k.monthly * o.alone
    return o.value(k, t), w * (o.right - t.bar), -(w ** 2) * o.var


def _beats(p: Option, o: Option, k: Kind, t: Terms) -> bool:
    a, b = _margin(p, k, t), _margin(o, k, t)
    return p is not o and all(x >= y for x, y in zip(a, b, strict=True)) and a != b


def _undominated(rows: np.ndarray, bar: float) -> np.ndarray:
    """Drops partial plans that another one equals or beats in value, in room above the bar and in certainty."""
    score = np.stack([rows[:, 0], rows[:, 2] - bar * rows[:, 1], -rows[:, 3]], axis=1)
    order = np.lexsort((-score[:, 2], -score[:, 1], -score[:, 0]))
    kept: list[int] = []
    front = np.empty((0, 3))
    for i in order:
        s = score[i]
        if len(front) and np.any(np.all(front >= s, axis=1)):
            continue
        kept.append(int(i))
        front = np.vstack([front, s])
    return np.array(kept)


def cases_to_prove(bar: float) -> int:
    """Cases in the measuring half that would do if the design made no mistake in any of them."""
    n = 0
    while UNSURE ** (1 / (n + 1)) < bar:
        n += 1
    return n
