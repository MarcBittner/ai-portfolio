"""What the desk believes about today's rate on one lane, and whether today still looks like the lane's history.

The unknown is the rate that half the carriers with a truck would accept. Each reply is a comparison with one
carrier's lowest acceptable rate, never a direct sight of it.
"""

import math
import re
from dataclasses import dataclass, replace

import numpy as np

ORDINARY_SD = 0.04  # how far an ordinary day moves the lane
BROKEN_SD = 0.20  # how far a broken day may move it
BROKEN_SHARE = 0.08  # about one day in twelve
ASK_ROOM = 0.10  # a carrier names a rate at most this far above the lowest it would take
STRAY = 0.02  # replies that say nothing about the rate, so that one odd number cannot run away with it
HISTORY_CALLS = 12.0  # the log's share of carriers with a truck counts as this many calls
MIN_PRICED = 12

GRID = np.arange(-80, 81) / 100  # log distance from the lane's usual rate
_Z = np.linspace(-6, 6, 4801)
_PHI = np.array([0.5 * (1 + math.erf(z / math.sqrt(2))) for z in _Z])


def phi(z):
    return np.interp(z, _Z, _PHI)


class BadLog(ValueError):
    """The message is shown to the reader."""


@dataclass(frozen=True)
class Lane:
    rate: float
    spread: float
    avail: tuple[float, float]  # calls that found a truck, calls that did not
    priced: int


def parse_log(text: str) -> list[tuple[int, str]]:
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip().lower()
        if not s or (i == 1 and re.search(r"rate|outcome|offer", s)):
            continue
        m = re.search(r"(?<![\d,.-])\$?(\d{1,2},\d{3}|\d{3,5})(?:\.\d\d)?[\s,;|]+(yes|no truck|no)$", s)
        if not m:
            raise BadLog(f"Line {i} of the offer log is not read: “{line.strip()[:40]}”. "
                         "Write a rate and yes, no or no truck, like: 2050 yes")
        rows.append((int(m[1].replace(",", "")), m[2]))
    if not rows:
        raise BadLog("The offer log has no rows. Write one offer per line, like: 2050 yes")
    return rows


def fit_lane(rows: list[tuple[int, str]]) -> Lane:
    """The rate and spread that best explain both the offers taken and the offers refused."""
    priced = [(r, o) for r, o in rows if o != "no truck"]
    if len(priced) < MIN_PRICED:
        raise BadLog(f"The offer log needs at least {MIN_PRICED} rows that say yes or no. It has {len(priced)}.")
    if len({o for _, o in priced}) < 2:
        raise BadLog("The offer log needs offers that were refused as well as offers that were taken. "
                     "One kind alone cannot show where carriers draw the line.")
    logs = np.log([r for r, _ in priced])
    took = np.array([o == "yes" for _, o in priced])
    centres = np.arange(logs.min(), logs.max() + 0.005, 0.005)
    best = (-np.inf, 0.0, 0.0)
    for spread in np.arange(3, 26) / 100:
        p = STRAY / 2 + (1 - STRAY) * phi((logs[None] - centres[:, None]) / spread)
        score = np.log(np.where(took, p, 1 - p)).sum(axis=1)
        k = int(score.argmax())
        best = max(best, (float(score[k]), float(centres[k]), float(spread)))
    found, none = len(priced) + 1, len(rows) - len(priced) + 1
    scale = HISTORY_CALLS / (found + none)
    return Lane(math.exp(best[1]), best[2], (found * scale, none * scale), len(priced))


def prior(broken_share: float) -> np.ndarray:
    """[ordinary or broken day, rate]"""
    def bell(sd):
        w = np.exp(-0.5 * (GRID / sd) ** 2)
        return w / w.sum()
    return np.stack([(1 - broken_share) * bell(ORDINARY_SD), broken_share * bell(BROKEN_SD)])


def yes_chance(lane: Lane, prices) -> np.ndarray:
    """[rate, price] chance that a carrier with a truck takes the price."""
    return phi((np.log(np.asarray(prices, dtype=float) / lane.rate)[None, :] - GRID[:, None]) / lane.spread)


def like_yes(lane, price):
    return STRAY / 2 + (1 - STRAY) * yes_chance(lane, np.atleast_1d(price)).T


def like_no(lane, price):
    return 1 - like_yes(lane, price)


def like_ask(lane, ask, offer, room: float = ASK_ROOM):
    """The lowest rate this carrier takes lies between the offer it refused, or the ask less its room, and the ask."""
    ask, offer = np.atleast_1d(ask).astype(float), np.atleast_1d(offer).astype(float)
    low = np.maximum(np.where(offer < ask, offer, 1.0), ask / (1 + room))
    between = yes_chance(lane, ask) - yes_chance(lane, low)
    return (STRAY * 0.05 + (1 - STRAY) * between).T


@dataclass(frozen=True)
class Learner:
    lane: Lane
    broken_share: float = BROKEN_SHARE
    weights: np.ndarray | None = None
    found: float | None = None
    none: float | None = None

    def __post_init__(self):
        if self.weights is None:
            object.__setattr__(self, "weights", prior(self.broken_share))
            object.__setattr__(self, "found", self.lane.avail[0])
            object.__setattr__(self, "none", self.lane.avail[1])

    def _seen(self, like) -> "Learner":
        w = self.weights * like[0]
        return replace(self, weights=w / w.sum(), found=self.found + 1)

    def yes(self, price) -> "Learner":
        return self._seen(like_yes(self.lane, price))

    def no(self, price) -> "Learner":
        return self._seen(like_no(self.lane, price))

    def ask(self, ask, offer) -> "Learner":
        return self._seen(like_ask(self.lane, ask, offer))

    def no_truck(self) -> "Learner":
        return replace(self, none=self.none + 1)

    def belief(self) -> np.ndarray:
        return self.weights.sum(axis=0)

    def rate(self) -> float:
        return self.lane.rate * math.exp(float(self.belief() @ GRID))

    def band(self) -> tuple[float, float]:
        c = np.cumsum(self.belief())
        low, high = (GRID[min(int(np.searchsorted(c, q)), len(GRID) - 1)] for q in (0.1, 0.9))
        return self.lane.rate * math.exp(low), self.lane.rate * math.exp(high)

    def ordinary(self) -> float:
        return float(self.weights[0].sum())

    def avail(self) -> float:
        return self.found / (self.found + self.none)

    def takes(self, prices) -> np.ndarray:
        """Chance that a carrier with a truck says yes, over everything still possible about today's rate."""
        return self.belief() @ yes_chance(self.lane, prices)


def price_steps(lane: Lane, miss: float) -> np.ndarray:
    """Round offers from 60 to 190 percent of the lane's usual rate, none dearer than missing the pickup."""
    step = 5 if lane.rate < 500 else 10 if lane.rate < 1000 else 25 if lane.rate < 3500 else 50 if lane.rate < 8000 \
        else 250
    p = np.arange(math.floor(lane.rate * 0.6 / step), math.ceil(lane.rate * 1.9 / step) + 1) * float(step)
    keep = p[p <= miss]
    if not len(keep):
        raise BadLog(f"A missed pickup that costs ${miss:,.0f} is cheaper than any offer worth making on this lane, "
                     f"where the going rate is ${lane.rate:,.0f}. Raise what a missed pickup costs.")
    return keep
