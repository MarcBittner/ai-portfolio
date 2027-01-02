"""What the model is told: the same function for training and for tonight."""

import math
from datetime import date, timedelta

from breadrows import maker

NAN = float("nan")
NAMES = ("weekday", "same weekday 1 week back", "2 weeks back", "3 weeks back", "yesterday",
         "mean of last 7 days", "price offer")


def build(series, day, offer):
    """`series`: {date: loaves, or NaN where not known} of one shop and bread, before `day`."""
    back = [series.get(day - timedelta(n), NAN) for n in (7, 14, 21, 1)]
    week = [v for v in (series.get(day - timedelta(n), NAN) for n in range(1, 8)) if not math.isnan(v)]
    mean = sum(week) / len(week) if len(week) >= 4 else NAN
    return [float(day.weekday()), *back, mean, float(offer)]


def day_values(book, way, repairs=None):
    """{shop: {bread: {day: loaves}}} from the loaded files.

    A: the lines that are left. B: NaN where a line of that day and bread is held.
    C: like B, after adding `repairs`: {(shop, day): [(bread, qty), ...]} for whole days."""
    days = [d.isoformat() for d in maker.days(maker.FILES_FROM, maker.TODAY)]
    values = {s: {b: {d: 0 for d in days} for b in maker.BREADS} for s in book.shops}
    for row in book.clean():
        values[row["shop"]][row["bread"]][row["day"]] += row["qty"]
    repairs = repairs if way == "C" else {}
    for (shop, day), sales in (repairs or {}).items():
        for bread, qty in sales:
            values[shop][bread][day] += qty
    if way != "A":
        for row in book.held():
            if (row["shop"], row["day"]) in (repairs or {}):
                continue
            for bread in [row["bread"]] if row["bread"] else maker.BREADS:
                values[row["shop"]][bread][row["day"]] = NAN
    return values


def tonight(values, offers):
    """The model's rows for tomorrow, one per bread, of one shop."""
    rows = {}
    for bread in maker.BREADS:
        series = {date.fromisoformat(d): v for d, v in values[bread].items()}
        rows[bread] = build(series, maker.TOMORROW, (maker.TOMORROW.isoformat(), bread) in offers)
    return rows
