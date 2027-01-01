"""The 60 made-up cases with their planted cause. Written before the method that is scored on them.

Every case is one product in two sizes in one store, over the same two years as the page's month. Around the planted
cause each has its own background: steady, seasonal or launched this year, past promotions, and sometimes an older
empty spell or promotion inside the weeks an analyst might call normal.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

from .world import NOW, PREV, STORES, Item, build

CAUSES = {
    "shelf": "empty shelf",
    "demand": "shoppers wanted less",
    "promo": "a promotion ended",
    "price": "price went up",
    "counting": "only the counting differed",
    "cannot": "nobody could tell",
}


@dataclass
class Case:
    id: str
    cause: str
    story: str
    items: list


def d(offset: int) -> date:
    return NOW + timedelta(offset)


def _pair(rng, n: int, store: str, falling_season: bool):
    """Two sizes of one product with a random background."""
    kind = rng.choices(["steady", "seasonal", "new this year"], [6, 2.5, 1.5])[0]
    level = rng.uniform(25, 100)
    pair = []
    for size, mult in ((1, 1.0), (2, rng.uniform(0.8, 1.6))):
        it = Item(f"p{n}-{size}", store, f"p{n}", f"Product {n}, size {size}", level * mult, rng.uniform(7, 20))
        if kind == "seasonal":
            it.season, it.peak = rng.uniform(0.2, 0.35), 7 if falling_season else 1
        if kind == "new this year":
            it.launched = date(2026, 3, 2) + timedelta(rng.randrange(120))
        pair.append(it)
    starts = [date(2025, 5, 4) + timedelta(7 * w) for w in rng.sample(range(0, 74), 7)]
    for it in pair:
        it.promos = [(s, s + timedelta(6), 1.4) for s in starts if s >= it.launched]
    if rng.random() < 0.35:  # an older empty spell inside the last eight weeks
        start = d(-rng.randrange(36, 52))
        pair[0].outages.append((start, start + timedelta(rng.randrange(5, 12)), "empty", 0.0))
    if rng.random() < 0.35:  # an older promotion inside them
        start = d(-rng.randrange(36, 50))
        for it in pair:
            it.promos.append((start, start + timedelta(6), 1.4))
    return kind, pair


def _empty(it, first: int, length: int, kind: str = "empty", share: float = 0.0):
    it.outages.append((d(first), d(first + length - 1), kind, share))


def _shelf(rng, k: int, pair):
    small, big = pair
    start, length = rng.randrange(2, 10), rng.randrange(9, 15)
    if k < 2:
        for it in pair:
            it.promos.append((d(start), d(start + 6), 1.5))
        _empty(big, start, 4, "soldout")
        _empty(big, start + 4, length)
        return "sold out on a promotion day"
    if k < 5:
        big.level = small.level * 2
        big.switch, small.switch = 0.45, 0.2
        _empty(big, start, length + 2)
        return "the big size empty while the small one sells more"
    if k < 8:
        big.wait, small.wait = 0.5, 0.5
        for it in pair:
            _empty(it, start, length - 1)
        return "a burst of sales after the shelf was filled again"
    if k < 11:
        for it in pair:
            it.shifts.append((NOW, 0.92))
            _empty(it, start, length + 2)
        return "shoppers wanted a little less in the same weeks as an empty shelf"
    if k < 13:
        for it in pair:
            _empty(it, start, length, "reserved")
        return "stock file says 3 units on hand, all reserved"
    if k < 16 and small.store == "chain":
        for it in pair:
            _empty(it, start, length + 5, "partial", rng.uniform(0.3, 0.55))
        return "only some of the chain's stores had it"
    for it in pair:
        _empty(it, start, length, "empty" if k % 2 else "soldout")
    if k % 2 == 0:
        for it in pair:
            _empty(it, start + length, 5)
    return "empty shelf"


def make_cases() -> list[Case]:
    rng = random.Random("cases-1")
    plan = ["shelf"] * 18 + ["demand"] * 12 + ["promo"] * 10 + ["price"] * 6 + ["counting"] * 8 + ["cannot"] * 6
    seen: dict[str, int] = {}
    cases = []
    for n, cause in enumerate(plan, 1):
        k = seen.get(cause, 0)
        seen[cause] = k + 1
        store = ("online", "chain", "video")[n % 3]
        if cause == "counting":
            store = ("video", "video", "video", "chain", "chain", "chain", "online", "online")[k]
        if cause == "shelf" and 13 <= k < 16:
            store = "chain"
        kind, pair = _pair(rng, n, store, cause == "demand")
        if cause == "shelf":
            story = _shelf(rng, k, pair)
        elif cause == "demand":
            factor = rng.uniform(0.68, 0.85)
            for it in pair:
                it.shifts.append((NOW + timedelta(rng.randrange(0, 4)), factor))
            story = f"shoppers wanted about {round((1 - factor) * 100)} percent less"
        elif cause == "promo":
            length, lift = rng.choice((7, 14)), rng.uniform(1.45, 1.8)
            for it in pair:
                it.promos = [p for p in it.promos if p[0] < PREV - timedelta(60)] + [
                    (PREV + timedelta(28 - length - 7), PREV + timedelta(20), lift)]
                if it.launched > date(2026, 6, 1):
                    it.promos.append((d(-56), d(-50), lift))
            story = f"a {length}-day promotion in the earlier weeks was not repeated"
        elif cause == "price":
            factor = rng.uniform(1.12, 1.24)
            for it in pair:
                it.prices = [(date(2026, 3, 1), 1.06), (date(2026, 5, 3), 1.0), (NOW, factor)]
            story = f"the price went up {round((factor - 1) * 100)} percent"
        elif cause == "counting":
            if store == "video":
                share = rng.uniform(0.22, 0.35)
                for it in pair:
                    it.cancels.append((PREV, d(-1), share))
                story = "many orders canceled in the earlier weeks"
            elif store == "chain":
                for it in pair:
                    it.spikes[PREV - timedelta(1)] = rng.uniform(4.5, 6.5)
                story = "a big Saturday that the chain's week puts elsewhere"
            else:
                for it in pair:
                    it.cogs = [(NOW, rng.uniform(0.46, 0.52))]
                story = "the store paid the brand less per unit; shoppers paid the same"
        else:
            if k < 2:
                for it in pair:
                    it.no_stock_file = True
                    _empty(it, 5, 11)
                story = "no stock file for this store"
            elif k < 4:
                for it in pair:
                    it.promos.append((d(6), d(17), 1.6))
                    _empty(it, 6, 12, "partial" if store == "chain" else "soldout", 0.4)
                story = "promotion and empty shelf on the same days"
            else:
                for it in pair:
                    it.launched = PREV - timedelta(6)
                    it.promos = []
                    it.shifts.append((NOW, 0.75))
                story = "product launched five weeks before the drop"
        cases.append(Case(f"c{n:02d}", cause, f"{story} ({kind}, {STORES[store]})", pair))
    return cases


def case_worlds(cases: list[Case]) -> tuple[dict, dict]:
    """All cases as one set of files, told apart by the column w, and each case's planted lost sales."""
    rows: dict = {}
    lost: dict = {}
    for case in cases:
        part, truth = build(case.id, case.items, f"world-{case.id}")
        for table, values in part.items():
            rows.setdefault(table, []).extend(values)
        lost[case.id] = (sum(v["lost_usd"] for (_, _, day), v in truth.items() if day >= NOW)
                         - sum(v["lost_usd"] for (_, _, day), v in truth.items() if PREV <= day < NOW))
    return rows, lost
