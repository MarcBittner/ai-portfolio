"""The three proof levels, used unchanged on today's trends and on the replayed past."""

import datetime as dt
from dataclasses import dataclass

RECENT = 4
NEW_FROM_NOTHING = 99.0


class FutureFigure(ValueError):
    pass


@dataclass(frozen=True)
class Limits:
    people: float
    growth: float
    season: float
    search: float
    sales: float


def as_known(rows, as_of: dt.date):
    return [r for r in rows if r["arrived"] <= as_of]


def _mean(values):
    return sum(values) / len(values) if values else None


def _ratio(a, b):
    if a is None or b is None:
        return None
    return a / b if b else NEW_FROM_NOTHING


def measure(as_of: dt.date, posts, search, sales) -> dict:
    """Each list holds one row per week, oldest first, and nothing that arrived after as_of."""
    for rows in (posts, search, sales):
        late = [r for r in rows if r["arrived"] > as_of]
        if late:
            raise FutureFigure(f"a figure that arrived on {late[0]['arrived']} was read on {as_of}")
    out = dict.fromkeys(
        ["people", "people_before", "growth", "season", "posts_to", "search", "search_before",
         "search_growth", "search_to", "sales", "sales_before", "sales_growth", "sales_to"])

    if len(posts) >= 2 * RECENT:
        now, before = posts[-RECENT:], posts[-2 * RECENT:-RECENT]
        share = lambda rows, k, s: sum(r[k] for r in rows) / sum(r[s] for r in rows)  # noqa: E731
        out["people"] = _mean([r["people"] for r in now])
        out["people_before"] = _mean([r["people"] for r in before])
        out["growth"] = _ratio(share(now, "people", "site"), share(before, "people", "site"))
        out["season"] = _ratio(share(now, "people", "site"), share(now, "ly_people", "ly_site"))
        out["posts_to"] = now[-1]["week"]

    if len(search) >= 2 * RECENT:
        # 0 means too few searches to show, so such a week is left out, not counted as none.
        shown = lambda rows: [r["trend"] / r["word"] for r in rows if r["trend"] and r["word"]]  # noqa: E731
        now, before = shown(search[-RECENT:]), shown(search[-2 * RECENT:-RECENT])
        out["search_to"] = search[-1]["week"]
        if len(now) >= RECENT - 1:
            out["search"] = _mean(now)
            out["search_before"] = _mean(before)
            out["search_growth"] = _ratio(out["search"], out["search_before"] or 0)

    if len(sales) >= 2 * RECENT:
        out["sales"] = _mean([r["units"] for r in sales[-RECENT:]])
        out["sales_before"] = _mean([r["units"] for r in sales[-2 * RECENT:-RECENT]])
        out["sales_growth"] = _ratio(out["sales"], out["sales_before"])
        out["sales_to"] = sales[-1]["week"]
    return out


def at_least(value, limit):
    return value is not None and value >= limit


def checks(m: dict, limits: Limits) -> dict:
    return {
        "posting": at_least(m["people"], limits.people) and at_least(m["growth"], limits.growth)
        and at_least(m["season"], limits.season),
        "searching": at_least(m["search_growth"], limits.search),
        "sales": at_least(m["sales_growth"], limits.sales),
    }


def passes(m: dict, level: int, limits: Limits) -> bool:
    got = checks(m, limits)
    return all(got[k] for k in ("posting", "searching", "sales")[:level])
