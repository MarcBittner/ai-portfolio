"""One run over the twelve pilots: measured, priced, corrected, judged."""

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

from paidoff import maths, model

DATA = Path(__file__).parent / "data"
SEED = 2027
WITH_SITES = 4
SMALL_SHARE = 0.05  # below this, the plans did not really change


@dataclass
class Log:
    suggested: int
    followed: int
    already: int  # followed, and the person's own plan already said the same
    changed: int

    @property
    def share(self) -> float:
        return self.changed / self.suggested if self.suggested else 0.0


@dataclass
class Idea:
    info: dict
    m: maths.Measured
    log: Log
    measured: float  # dollars a year as measured
    measured_low: float
    measured_high: float
    percent: float  # measured effect, percent of own baseline
    corrected: float | None  # percent, after the correction
    effect: float | None  # corrected effect in the measure's unit
    value: float | None
    low: float | None
    high: float | None
    hours: float | None
    draws: np.ndarray | None = None  # value in each draw
    top_share: float | None = None
    verdict: str = ""
    more_sites: int | None = None

    def __getattr__(self, key):
        try:
            return self.__dict__["info"][key]
        except KeyError:
            raise AttributeError(key) from None


def price(info: dict, effect, share: float) -> model.Money:
    return model.money(effect, info["volume"], info["worth"], info["cost"], info["through"], share,
                       info.get("named_hours"), info.get("hours_per_unit"))


def load_ideas() -> list[dict]:
    return yaml.safe_load((DATA / "ideas.yaml").read_text())


def load_rows() -> dict[str, np.ndarray]:
    rows: dict[str, np.ndarray] = {}
    with open(DATA / "weeks.csv", newline="") as f:
        for r in csv.DictReader(f):
            site = int(r["site"].split()[1]) - 1
            rows.setdefault(r["idea"], np.full((12, 24), np.nan))[site, int(r["week"]) - 1] = float(r["value"])
    return rows


def count_log() -> dict[str, Log]:
    counts: dict[str, list[int]] = {}
    with open(DATA / "log.csv", newline="") as f:
        for r in csv.DictReader(f):
            c = counts.setdefault(r["idea"], [0, 0, 0, 0])
            followed = r["went_out"] == r["suggested"]
            same = r["own_plan"] == r["suggested"]
            c[0] += 1
            c[1] += followed
            c[2] += followed and same
            c[3] += followed and not same
    return {k: Log(*v) for k, v in counts.items()}


def _top_share_of(values: list[np.ndarray], i: int) -> float:
    return float(model.top_share(np.column_stack(values))[i])


def _more_sites(judged: list[Idea], i: int, effects, ses) -> int | None:
    """Further pilot sites (each with two comparison sites) until fewer than 1 in 10 or more than 9 in 10
    draws put the idea in the best three, keeping its corrected effect and shrinking its spread."""
    for extra in range(1, 25):
        s = ses.copy()
        s[i] *= np.sqrt(WITH_SITES / (WITH_SITES + extra))
        y = effects.copy()
        draws = model.correct(y, s, SEED)
        values = [price(j.info, draws[:, k] / 100 * j.m.base, j.log.share).value for k, j in enumerate(judged)]
        share = _top_share_of(values, i)
        if share < model.STOP_BELOW or share > 1 - model.STOP_BELOW:
            return extra
    return None


@lru_cache(maxsize=1)
def run() -> dict[str, Idea]:
    rows, logs = load_rows(), count_log()
    ideas = []
    for info in load_ideas():
        m = maths.measure(rows[info["id"]], WITH_SITES, info["better"])
        log = logs[info["id"]]
        point, low, high = (price(info, x, log.share) for x in (m.effect, m.low, m.high))
        ideas.append(Idea(
            info=info, m=m, log=log, measured=float(point.value), measured_low=float(low.value),
            measured_high=float(high.value), percent=m.effect / m.base * 100, corrected=None, effect=None,
            value=None, low=None, high=None,
            hours=None if point.hours is None else float(point.hours),
        ))

    judged = [i for i in ideas if i.m.can_tell]
    effects = np.array([i.percent for i in judged])
    # The spread is widened because it comes from only a few sites.
    ses = np.array([i.m.se / i.m.base * 100 * maths.t975(i.m.df) / 1.96 for i in judged])
    draws = model.correct(effects, ses, SEED)
    for k, idea in enumerate(judged):
        d = draws[:, k] / 100 * idea.m.base
        idea.corrected = float(draws[:, k].mean())
        idea.effect = idea.corrected / 100 * idea.m.base
        point = price(idea.info, idea.effect, idea.log.share)
        idea.value = float(point.value)
        low, high = np.quantile(d, [0.025, 0.975])
        idea.low = float(price(idea.info, low, idea.log.share).value)
        idea.high = float(price(idea.info, high, idea.log.share).value)
        idea.hours = None if point.hours is None else float(point.hours)
        idea.draws = price(idea.info, d, idea.log.share).value

    shares = model.top_share(np.column_stack([i.draws for i in judged]))
    for idea, share in zip(judged, shares, strict=True):
        idea.top_share = float(share)
    best = best_three(ideas)
    for k, idea in enumerate(judged):
        if idea.id in best:
            idea.verdict = "Scale"
        elif idea.top_share < model.STOP_BELOW:
            idea.verdict = "Stop"
        else:
            idea.verdict = "Measure longer"
            idea.more_sites = _more_sites(judged, k, effects, ses)
    for idea in ideas:
        if not idea.m.can_tell:
            idea.verdict = "Measure longer"
    return {i.id: i for i in ideas}


def best_three(ideas) -> list[str]:
    known = sorted((i for i in ideas if i.value is not None and i.value > 0), key=lambda i: -i.value)
    return [i.id for i in known[: model.TOP]]


def changes_needed(ideas: dict[str, Idea], key: str) -> float | None:
    """The share of plans that would have to change before this idea passed the third best of the rest.
    None when even every plan changing would not do it."""
    idea = ideas[key]
    third = sorted((i.value for i in ideas.values() if i.id != key and i.value is not None), reverse=True)[2]
    gross_all = float(price(idea.info, idea.effect, 1.0).gross)
    if gross_all <= 0:
        return None
    share = (third + idea.cost) / gross_all
    return share if share <= 1 else None
