"""Made-up shops: the three daily files as the stores would send them, and the planted truth behind them.

A "world" is one independent set of files. The page shows one world ("month"); each of the 60 cases is another.
The truth (what shoppers wanted, what an empty shelf cost) is kept apart and never read by the method.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

NOW = date(2026, 11, 29)  # Sunday; four whole weeks under review
PREV = NOW - timedelta(28)
LAST_DAY = NOW + timedelta(27)
PULLED = date(2026, 12, 31)  # the day the files were downloaded: later refunds are not in them
FIRST = date(2025, 3, 1)
STORES = {"online": "online store", "chain": "store chain", "video": "video shop"}
DOW = [0.9, 0.9, 0.95, 1.0, 1.1, 1.2, 1.05]  # Monday first
CANCEL, REFUND, ELASTICITY, CHAIN_STORES = 0.04, 0.07, -2.2, 400

TABLES = {
    "calendar": "w VARCHAR, s VARCHAR, sku VARCHAR, d DATE, regular_price DOUBLE, paid_price DOUBLE, promo BOOLEAN",
    "products": "w VARCHAR, sku VARCHAR, family VARCHAR, name VARCHAR",
    # Field names of the public vendor sales and inventory reports.
    "online_sales": "w VARCHAR, startDate DATE, sku VARCHAR, orderedRevenue DOUBLE, orderedUnits BIGINT, "
    "shippedRevenue DOUBLE, shippedCogs DOUBLE, shippedUnits BIGINT, customerReturns BIGINT, glanceViews BIGINT",
    "online_stock": "w VARCHAR, startDate DATE, sku VARCHAR, sellableOnHandInventoryUnits BIGINT",
    "chain_daily": "w VARCHAR, day DATE, sku VARCHAR, units BIGINT, sales_usd DOUBLE, "
    "stores_total BIGINT, stores_with_stock BIGINT",
    "video_orders": "w VARCHAR, order_day DATE, sku VARCHAR, units BIGINT, gmv_usd DOUBLE, "
    "canceled_units BIGINT, canceled_usd DOUBLE",
    "video_refunds": "w VARCHAR, order_day DATE, refund_day DATE, sku VARCHAR, units BIGINT, usd DOUBLE",
    "video_stock": "w VARCHAR, day DATE, sku VARCHAR, on_hand BIGINT, reserved BIGINT",
}


def days(start: date, end: date):
    return [start + timedelta(i) for i in range((end - start).days + 1)]


@dataclass
class Item:
    """One product in one store, with everything that happens to it."""

    sku: str
    store: str
    family: str
    name: str
    level: float
    price: float
    season: float = 0.0  # amplitude of a yearly wave
    peak: int = 7  # month of the peak
    launched: date = FIRST
    promos: list = field(default_factory=list)  # (first day, last day, lift)
    prices: list = field(default_factory=list)  # (from day, factor)
    shifts: list = field(default_factory=list)  # (from day, factor on demand)
    spikes: dict = field(default_factory=dict)  # day -> factor
    outages: list = field(default_factory=list)  # (first, last, kind, share); kind empty|soldout|partial|reserved
    cancels: list = field(default_factory=list)  # (first, last, share canceled)
    cogs: list = field(default_factory=list)  # (from day, share of the price the store pays the brand)
    switch: float = 0.25  # of missed shoppers, the share who take the other size
    wait: float = 0.2  # and the share who buy when it is back
    no_stock_file: bool = False


def _count(rng: random.Random, mean: float) -> int:
    return max(0, round(rng.gauss(mean, math.sqrt(mean)))) if mean > 0 else 0


def _latest(changes: list, day: date, default: float) -> float:
    for start, value in sorted(changes, reverse=True):
        if day >= start:
            return value
    return default


def build(w: str, items: list[Item], seed: str) -> tuple[dict, dict]:
    """Return (rows by table, planted truth by (store, sku, day))."""
    rng = random.Random(seed)
    rows: dict[str, list] = {t: [] for t in TABLES}
    truth: dict = {}
    for sku, fam, name in sorted({(i.sku, i.family, i.name) for i in items}):
        rows["products"].append((w, sku, fam, name))
    groups: dict = {}
    for item in items:
        groups.setdefault((item.store, item.family), []).append(item)
    for (store, _), pair in sorted(groups.items()):
        _family(rng, w, store, pair, rows, truth)
    return rows, truth


def _family(rng, w, store, pair, rows, truth):
    waiting = {i.sku: 0 for i in pair}
    week_noise = {}
    backlog = {i.sku: 0 for i in pair}
    for day in days(FIRST, LAST_DAY):
        state = {}
        for i in pair:
            if day < i.launched:
                continue
            week = (i.sku, day.toordinal() // 7)
            if week not in week_noise:
                week_noise[week] = math.exp(rng.gauss(0, 0.06))
            promo = next((lift for a, b, lift in i.promos if a <= day <= b), None)
            regular = round(i.price * _latest(i.prices, day, 1.0), 2)
            paid = round(regular * (0.88 if promo else 1.0), 2)
            wave = 1 + i.season * math.cos((day.timetuple().tm_yday - (i.peak - 0.5) * 30.4) / 365 * 2 * math.pi)
            mean = (i.level * DOW[day.weekday()] * wave * _latest(i.shifts, day, 1.0) * (promo or 1.0)
                    * (regular / i.price) ** ELASTICITY * i.spikes.get(day, 1.0) * week_noise[week])
            kind, share = next(((k, s) for a, b, k, s in i.outages if a <= day <= b), ("full", 1.0))
            wanted = _count(rng, mean)
            if kind in ("empty", "reserved"):
                served = 0
            elif kind == "soldout":
                served = round(wanted * 0.5)
            elif kind == "partial":
                served = round(wanted * share)
            else:
                share = 1.0 if store != "chain" else rng.uniform(0.975, 1.0)
                served = wanted
            state[i.sku] = dict(item=i, promo=promo is not None, regular=regular, paid=paid, kind=kind,
                                share=share, wanted=wanted, sold=served, missed=wanted - served,
                                switched=0, waited=0)
        # Who was turned away: some take the other size today, some come back once the shelf is filled.
        for sku, x in state.items():
            if x["missed"] > 0:
                other = next((y for o, y in state.items() if o != sku and y["kind"] == "full"), None)
                if other:
                    moved = round(x["missed"] * x["item"].switch)
                    other["sold"] += moved
                    x["switched"] = moved
                waiting[sku] += round(x["missed"] * x["item"].wait)
        for sku, x in state.items():
            if x["kind"] == "full" and waiting[sku] > 0:
                back = math.ceil(waiting[sku] / 2)
                waiting[sku] -= back
                x["sold"] += back
                x["waited"] = back
        for sku, x in state.items():
            _write(rng, w, store, day, sku, x, rows, backlog)
            truth[(store, sku, day)] = dict(
                wanted=x["wanted"], lost_usd=(x["missed"] - x["switched"]) * x["paid"] - x["waited"] * x["paid"])


def _write(rng, w, store, day, sku, x, rows, backlog):
    i, sold, paid, kind = x["item"], x["sold"], x["paid"], x["kind"]
    rows["calendar"].append((w, store, sku, day, x["regular"], paid, x["promo"]))
    empty = kind in ("empty", "reserved", "soldout")
    shelf = rng.randint(4, 9) * round(i.level)
    if store == "online":
        shipped = backlog[sku] + round(sold * 0.6)
        backlog[sku] = sold - round(sold * 0.6)
        cogs_share = _latest(i.cogs, day, 0.62)
        rows["online_sales"].append((w, day, sku, round(sold * paid, 2), sold, round(shipped * paid, 2),
                                     round(shipped * x["regular"] * cogs_share, 2), shipped,
                                     _count(rng, sold * 0.02), _count(rng, x["wanted"] * 11)))
        if not i.no_stock_file:
            rows["online_stock"].append((w, day, sku, -rng.randint(0, 6) if empty else shelf))
    elif store == "chain":
        with_stock = 0 if kind in ("empty", "reserved") else round(CHAIN_STORES * x["share"])
        if not i.no_stock_file:
            rows["chain_daily"].append((w, day, sku, sold, round(sold * paid, 2), CHAIN_STORES, with_stock))
        else:
            rows["chain_daily"].append((w, day, sku, sold, round(sold * paid, 2), None, None))
    else:
        cancel = next((c for a, b, c in i.cancels if a <= day <= b), CANCEL)
        canceled = _count(rng, sold * cancel / (1 - cancel - REFUND))
        refunded = _count(rng, sold * REFUND / (1 - cancel - REFUND))
        gross = sold + canceled + refunded
        rows["video_orders"].append((w, day, sku, gross, round(gross * paid, 2), canceled, round(canceled * paid, 2)))
        lags: dict = {}
        for _ in range(refunded):
            lag = min(40, 3 + int(rng.expovariate(1 / 9)))
            lags[lag] = lags.get(lag, 0) + 1
        for lag, n in sorted(lags.items()):
            if day + timedelta(lag) <= PULLED:
                rows["video_refunds"].append((w, day, day + timedelta(lag), sku, n, round(n * paid, 2)))
        if not i.no_stock_file:
            if kind == "reserved":
                rows["video_stock"].append((w, day, sku, 3, 3))
            else:
                rows["video_stock"].append((w, day, sku, 0 if empty else shelf, 0 if empty else rng.randint(0, 5)))


# ---- the month the page shows -------------------------------------------------------------------

FAMILIES = [
    # family, name, sizes (label, level, price), season, peak, launched
    ("oat", "Oat bars", (("box of 6", 1.0, 9.0), ("box of 12", 1.5, 16.0)), 0.05, 1, FIRST),
    ("cold", "Cold brew concentrate", (("small bottle", 0.8, 11.0), ("large bottle", 0.9, 19.0)), 0.35, 7, FIRST),
    ("cocoa", "Cocoa mix", (("small tin", 0.6, 8.0), ("large tin", 0.7, 14.0)), 0.3, 1, FIRST),
    ("trail", "Trail mix", (("single bag", 1.0, 7.0), ("family bag", 1.1, 15.0)), 0.0, 7, FIRST),
    ("granola", "Granola", (("small bag", 0.9, 8.0), ("large bag", 1.2, 13.0)), 0.0, 7, FIRST),
    ("drops", "Electrolyte drops", (("single", 0.8, 12.0), ("three-pack", 0.7, 28.0)), 0.1, 7, date(2026, 7, 6)),
]
STORE_LEVEL = {"online": 110.0, "chain": 85.0, "video": 22.0}


def month_items() -> list[Item]:
    items = []
    for fam, name, sizes, season, peak, launched in FAMILIES:
        for n, (label, mult, price) in enumerate(sizes):
            sku = f"{fam}-{n + 1}"
            for store, base in STORE_LEVEL.items():
                it = Item(sku, store, fam, f"{name} ({label})", base * mult, price, season, peak, launched)
                for first in (date(2025, 6, 8), date(2025, 12, 7), date(2026, 3, 15), date(2026, 7, 12),
                              date(2026, 9, 20)):
                    if first >= launched:
                        it.promos.append((first, first + timedelta(6), 1.35))
                if fam == "trail":
                    it.prices = [(date(2026, 2, 1), 1.05), (date(2026, 6, 1), 0.98), (NOW, 1.07)]
                if fam == "oat":
                    it.prices = [(date(2026, 4, 5), 1.06), (date(2026, 8, 2), 1.0)]
                items.append(it)
    by = {(i.store, i.sku): i for i in items}
    # Inside the last eight weeks: a promotion week online, and a short empty spell for the same three.
    for sku in ("oat-2", "granola-2", "trail-2"):
        by["online", sku].promos.append((date(2026, 10, 4), date(2026, 10, 10), 1.35))
        by["online", sku].outages.append((date(2026, 10, 19), date(2026, 10, 23), "empty", 0.0))
    # The shelf was empty for nine days in the online store, for three big sellers.
    for sku in ("oat-2", "granola-2", "trail-2"):
        by["online", sku].outages.append((date(2026, 12, 5), date(2026, 12, 13), "empty", 0.0))
    # A promotion that ran late in the earlier four weeks and was not repeated.
    for sku in ("oat-1", "oat-2", "granola-1", "granola-2"):
        by["chain", sku].promos.append((date(2026, 11, 22), date(2026, 11, 28), 1.4))
    # Some stores of the chain ran short.
    by["chain", "cocoa-2"].outages.append((date(2026, 12, 6), date(2026, 12, 12), "partial", 0.6))
    # Shoppers want a little less of two things.
    for store in STORE_LEVEL:
        by[store, "granola-1"].shifts.append((NOW, 0.93))
        by[store, "cocoa-1"].shifts.append((NOW, 0.95))
    # The video shop: a wave of canceled orders in the earlier weeks flatters them.
    for i in items:
        if i.store == "video":
            i.cancels.append((date(2026, 11, 8), date(2026, 11, 28), 0.22))
    # A burst on one Saturday that the chain's own week puts elsewhere.
    for sku in ("oat-2", "trail-1", "granola-2"):
        by["chain", sku].spikes[date(2026, 10, 31)] = 2.4
    return items


def month() -> tuple[dict, dict]:
    return build("month", month_items(), "month-1")
