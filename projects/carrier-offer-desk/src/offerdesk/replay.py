"""Covers the same invented loads with and without each part, and says what the part is worth in dollars a load."""

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from .learn import (
    ASK_ROOM,
    BROKEN_SHARE,
    ORDINARY_SD,
    Lane,
    like_ask,
    like_no,
    price_steps,
    prior,
    yes_chance,
)
from .plan import plan

DAYS = ("Ordinary day", "Tight day", "Loose day")
SEED = 20
NAMES_A_RATE = 0.6
LADDER_START = 0.95


class Settings(BaseModel):
    broken_per_100: int = Field(8, ge=0, le=100)
    tight_pct: int = Field(25, ge=0, le=60)
    loose_pct: int = Field(15, ge=0, le=40)
    misread_pct: int = Field(5, ge=0, le=100)
    no_truck_pct: int = Field(20, ge=0, le=80)
    ask_room_pct: int = Field(10, ge=1, le=60)
    ladder_step: int = Field(50, ge=5, le=500)
    upkeep: int = Field(3, ge=0, le=500)
    loads: int = Field(300, ge=50, le=400)


class Gain(BaseModel):
    gain: float
    error: float


class Part(BaseModel):
    key: Literal["whole", "rate_named", "reason", "day_check"]
    by_day: list[Gain]
    blend: Gain
    upkeep: int
    verdict: str
    pays_from: int | None


class Result(BaseModel):
    name: str
    cost: int
    covered: float


class Bucket(BaseModel):
    said: str
    calls: int
    came_true: float | None


class Replay(BaseModel):
    parts: list[Part]
    results: list[list[Result]]
    honesty: list[list[Bucket]]
    calls: int


def verdict(gain: float, error: float, upkeep: float) -> str:
    if gain - 1.96 * error > upkeep:
        return "Keep it"
    return "Drop it" if gain + 1.96 * error < upkeep else "No proof"


def blend(days: list[tuple[float, float]], broken_per_100: float) -> tuple[float, float]:
    b = broken_per_100 / 100
    shares = (1 - b, b / 2, b / 2)
    return (sum(s * g for s, (g, _) in zip(shares, days, strict=True)),
            math.sqrt(sum((s * e) ** 2 for s, (_, e) in zip(shares, days, strict=True))))


def pays_from(days: list[tuple[float, float]], upkeep: float) -> int | None:
    """Broken days in 100 from which the part gains more than its upkeep on average, or None."""
    return next((b for b in range(101) if blend(days, b)[0] > upkeep + 1e-9), None)


class World:
    """The same carriers, moods and mistakes for every policy, so that a difference comes from the policy."""

    def __init__(self, lane: Lane, s: Settings, day: int, calls: int):
        rng = np.random.default_rng([SEED, day])
        shape = (s.loads, calls)
        shift = (0.0, math.log(1 + s.tight_pct / 100), math.log(1 - s.loose_pct / 100))[day]
        centre = shift + rng.normal(0, ORDINARY_SD, s.loads)
        self.lowest = lane.rate * np.exp(centre[:, None] + rng.normal(0, lane.spread, shape))
        self.ask = self.lowest * (1 + rng.uniform(0, s.ask_room_pct / 100, shape))
        self.truck = rng.random(shape) >= s.no_truck_pct / 100
        self.names = rng.random(shape) < NAMES_A_RATE
        self.misread = rng.random(shape) < s.misread_pct / 100


def desk_policy(lane: Lane, w: World, miss: float, reason=True, day_check=True, rate_named=True):
    loads, calls = w.lowest.shape
    prices = price_steps(lane, miss)
    yes = yes_chance(lane, prices)
    weights = np.repeat(prior(BROKEN_SHARE if day_check else 0.0)[None], loads, axis=0)
    found, none = np.full(loads, lane.avail[0]), np.full(loads, lane.avail[1])
    cost, open_ = np.full(loads, float(miss)), np.ones(loads, dtype=bool)
    covered, said, true = np.zeros(loads, dtype=bool), [], []
    ahead = plan(weights.sum(axis=1), yes, prices, miss, calls, found / (found + none))
    for k in range(calls):
        offer = ahead.offers[:, 0]
        p = found / (found + none) * (weights.sum(axis=1) * yes[:, np.searchsorted(prices, offer)].T).sum(axis=1)
        took = w.truck[:, k] & (offer >= w.lowest[:, k])
        said.append(p[open_])
        true.append(took[open_])
        cost[open_ & took], covered[open_ & took] = offer[open_ & took], True
        open_ &= ~took
        price_no = w.truck[:, k] ^ w.misread[:, k]
        asks = price_no & w.truck[:, k] & w.names[:, k] & rate_named
        like = np.where(asks[:, None], like_ask(lane, w.ask[:, k], offer, ASK_ROOM), like_no(lane, offer))
        used = price_no if reason else np.ones(loads, dtype=bool)
        weights = np.where(used[:, None, None], weights * like[:, None], weights)
        weights /= weights.sum(axis=(1, 2), keepdims=True)
        found, none = found + used, none + ~used
        ahead = plan(weights.sum(axis=1), yes, prices, miss, calls - k - 1, found / (found + none))
        take = open_ & asks & (w.ask[:, k] <= ahead.cost)
        cost[take], covered[take] = w.ask[take, k], True
        open_ &= ~take
    return cost, covered, np.concatenate(said), np.concatenate(true)


def ladder_policy(lane: Lane, w: World, miss: float, step: float):
    loads, calls = w.lowest.shape
    cost, open_ = np.full(loads, float(miss)), np.ones(loads, dtype=bool)
    for k in range(calls):
        offer = min(lane.rate * LADDER_START + k * step, miss)
        took = open_ & w.truck[:, k] & (offer >= w.lowest[:, k])
        cost[took] = offer
        open_ &= ~took
        close = w.ask[:, k] <= (offer + step if k < calls - 1 else miss)
        take = open_ & w.truck[:, k] & ~w.misread[:, k] & w.names[:, k] & close
        cost[take] = w.ask[take, k]
        open_ &= ~take
    return cost, ~open_


BUCKETS = ((0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 1.01))


def buckets(said, true) -> list[Bucket]:
    out = []
    for low, high in BUCKETS:
        here = (said >= low) & (said < high)
        out.append(Bucket(said=f"{round(low * 100)} to {min(100, round(high * 100))}%", calls=int(here.sum()),
                          came_true=float(true[here].mean()) if here.any() else None))
    return out


def replay(lane: Lane, s: Settings, calls: int = 7, miss: float = 3900) -> Replay:
    gains = {"whole": [], "rate_named": [], "reason": [], "day_check": []}
    results, honesty = [], []
    for day in range(3):
        w = World(lane, s, day, calls)
        full, covered, said, true = desk_policy(lane, w, miss)
        ladder = ladder_policy(lane, w, miss, s.ladder_step)
        others = {"whole": ladder, "rate_named": desk_policy(lane, w, miss, rate_named=False)[:2],
                  "reason": desk_policy(lane, w, miss, reason=False)[:2],
                  "day_check": desk_policy(lane, w, miss, day_check=False)[:2]}
        for key, (cost, _) in others.items():
            d = cost - full
            gains[key].append((float(d.mean()), float(d.std(ddof=1) / math.sqrt(s.loads))))
        rows = [("This desk", full, covered), ("Rate ladder", *ladder), ("Named rates ignored", *others["rate_named"]),
                ("Every no counts as price", *others["reason"]),
                ("No ordinary-day check", *others["day_check"])]
        results.append([Result(name=n, cost=round(float(c.mean())), covered=float(v.mean())) for n, c, v in rows])
        honesty.append(buckets(said, true))
    parts = []
    for key, days in gains.items():
        g, e = blend(days, s.broken_per_100)
        upkeep = s.upkeep * (3 if key == "whole" else 1)
        parts.append(Part(key=key, by_day=[Gain(gain=a, error=b) for a, b in days], upkeep=upkeep,
                          blend=Gain(gain=g, error=e), verdict=verdict(g, e, upkeep),
                          pays_from=pays_from(days, upkeep)))
    return Replay(parts=parts, results=results, honesty=honesty, calls=calls)
