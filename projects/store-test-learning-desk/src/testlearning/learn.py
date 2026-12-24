"""What past tests say about a change at one store, and what running it there is worth.

A test result is a noisy reading of a true effect. The true effect of a play at a store is modelled as
play + play-in-this-vertical + play-at-this-store, each a normal draw around zero. Everything is therefore
jointly normal, so the estimate is a weighted sum of the results and each weight can be shown.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from .ledger import Test

MIN_ORDERS = 30
SPLIT_P = 0.001
TEST_DAYS = 28
HORIZON_DAYS = 180
Z80 = 1.2815515655446004


@dataclass(frozen=True)
class Rules:
    split: bool = True
    case_studies: bool = True
    few_orders: bool = True
    sharing: bool = True


@dataclass(frozen=True)
class Judgement:
    used: bool
    reason: str = ""
    warning: str = ""


@dataclass(frozen=True)
class Components:
    """Standard deviations of the three layers of the true effect, on the log scale."""
    play: float
    vertical: float
    store: float


@dataclass(frozen=True)
class Point:
    store: str
    vertical: str
    y: float
    v: float


@dataclass(frozen=True)
class Contribution:
    test: Test
    weight: float
    points: float


@dataclass
class Estimate:
    uplift: float
    low: float
    high: float
    p_better: float
    mean: float
    var: float
    contributions: list[Contribution] = field(default_factory=list)


@dataclass(frozen=True)
class WinLibrary:
    uplift: float
    wins: int
    tests: list[Test]


@dataclass(frozen=True)
class Value:
    gain: float
    net: float
    smallest_visible: float


GRID = [Components(p, v, s) for p in (.01, .025, .05, .1) for v in (.005, .02, .05) for s in (.005, .02, .05)]
_G = np.array([[g.play ** 2, g.vertical ** 2, g.store ** 2] for g in GRID])


def phi(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2))


def split_p(a: int, b: int) -> float:
    """Chance of a split this uneven if traffic was really shared 50/50 (chi-square, one degree of freedom)."""
    half = (a + b) / 2
    return math.erfc(math.sqrt(((a - half) ** 2 + (b - half) ** 2) / half / 2))


def judge(t: Test, store: str, rules: Rules) -> Judgement:
    if rules.sharing and not t.shared and t.store != store:
        return Judgement(False, "private")
    if rules.case_studies and t.source == "case_study":
        return Judgement(False, "case_study")
    if rules.split and split_p(t.visitors_a, t.visitors_b) < SPLIT_P:
        return Judgement(False, "split")
    if not t.readable or (rules.few_orders and min(t.orders_a, t.orders_b) < MIN_ORDERS):
        return Judgement(False, "few_orders")
    early = t.visitors_a + t.visitors_b < 0.9 * t.planned_visitors
    return Judgement(True, warning="stopped_early" if early else "")


def _solve(points: list[Point], store: str, vertical: str, comps: np.ndarray):
    """For each row of comps: mean, variance, weights and log likelihood of the results."""
    n = len(points)
    prior = comps.sum(axis=1)
    if not n:
        return np.zeros(len(comps)), prior, np.zeros((len(comps), 0)), np.zeros(len(comps))
    stores, verts = np.array([p.store for p in points]), np.array([p.vertical for p in points])
    y, v = np.array([p.y for p in points]), np.array([p.v for p in points])
    layers = np.stack([np.ones((n, n)), verts[:, None] == verts, stores[:, None] == stores]).astype(float)
    cross = np.stack([np.ones(n), verts == vertical, stores == store]).astype(float)
    k = np.einsum("gl,lij->gij", comps, layers) + np.diag(v)
    c = comps @ cross
    chol = np.linalg.cholesky(k)
    rhs = np.stack([np.broadcast_to(y, c.shape), c], axis=2)
    sol = np.linalg.solve(k, rhs)
    w = sol[:, :, 1]
    loglik = -0.5 * (sol[:, :, 0] @ y) - np.log(np.diagonal(chol, axis1=1, axis2=2)).sum(axis=1)
    return w @ y, prior - (w * c).sum(axis=1), w, loglik


def condition(points: list[Point], store: str, vertical: str, comp: Components):
    m, var, w, _ = _solve(points, store, vertical, np.array([[comp.play ** 2, comp.vertical ** 2, comp.store ** 2]]))
    return float(m[0]), float(var[0]), w[0]


class Learner:
    """Estimates for one store at a time: what a store may learn from depends on who is asking."""

    def __init__(self, tests: list[Test], rules: Rules):
        self.tests, self.rules = tests, rules
        self._views: dict[str, tuple[dict[str, list[Test]], np.ndarray]] = {}
        self._loglik: dict[tuple[str, ...], np.ndarray] = {}

    def _view(self, store: str):
        # Stores with the same set of usable tests share one view.
        key = store if any(t.store == store and not t.shared for t in self.tests) else ""
        if key not in self._views:
            plays: dict[str, list[Test]] = {}
            for t in self.tests:
                if judge(t, store, self.rules).used:
                    plays.setdefault(t.play, []).append(t)
            ll = np.zeros(len(GRID))
            for ts in plays.values():
                ids = tuple(t.test_id for t in ts)
                if ids not in self._loglik:
                    self._loglik[ids] = _solve(_points(ts), "", "", _G)[3]
                ll = ll + self._loglik[ids]
            g = np.exp(ll - ll.max())
            self._views[key] = plays, g / g.sum()
        return self._views[key]

    def estimate(self, play: str, store: str, vertical: str) -> Estimate:
        plays, g = self._view(store)
        ts = plays.get(play, [])
        m, var, w, _ = _solve(_points(ts), store, vertical, _G)
        mean = float(g @ m)
        total = float(g @ (var + m ** 2) - mean ** 2)
        sd = math.sqrt(total)
        weights = g @ w if ts else []
        # Weights act on the log scale; this factor makes the shown points add up to the shown percentage.
        scale = 100 * math.expm1(mean) / mean if abs(mean) > 1e-12 else 100.0
        parts = [Contribution(t, float(a), float(a) * t.y * scale) for t, a in zip(ts, weights, strict=True)]
        return Estimate(math.expm1(mean), math.expm1(mean - Z80 * sd), math.expm1(mean + Z80 * sd),
                        phi(mean / sd), mean, total, sorted(parts, key=lambda c: -abs(c.points)))


def _points(ts: list[Test]) -> list[Point]:
    return [Point(t.store, t.vertical, t.y, t.v) for t in ts]


def is_win(t: Test) -> bool:
    """What a testing tool calls a winner: B ahead, two-sided p under 0.05."""
    return t.readable and t.y > 1.959964 * math.sqrt(t.v)


def win_library(tests: list[Test], play: str) -> WinLibrary:
    """The habit this desk replaces: average the uplift of the winners and quote it."""
    wins = [t for t in tests if t.play == play and is_win(t)]
    return WinLibrary(sum(math.expm1(t.y) for t in wins) / len(wins) if wins else 0.0, len(wins), wins)


def trial_value(mean: float, var: float, daily_visitors: float, conversion: float, aov: float, margin: float,
               build_cost: float) -> Value:
    """Extra margin over 180 days from a 4-week test that ships only if the estimate after it is above zero.

    An uncertain change is worth testing because a bad one is dropped. That option is worth something only
    if the store has the traffic to learn the answer.
    """
    n = daily_visitors * TEST_DAYS
    noise = 4 * (1 - conversion) / (n * conversion)
    s = var / math.sqrt(var + noise)
    z = mean / s
    kept = mean * phi(z) + s * math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
    per_day = daily_visitors * conversion * aov * margin
    gain = per_day * (mean * TEST_DAYS / 2 + kept * (HORIZON_DAYS - TEST_DAYS))
    # 2.8 standard errors: 5% false alarms, 80% chance to notice.
    return Value(gain, gain - build_cost, math.expm1(2.8 * math.sqrt(noise)))
