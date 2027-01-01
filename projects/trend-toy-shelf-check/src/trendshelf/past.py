"""The made-up past: replayed week by week, and searched for curves like today's."""

import csv
import datetime as dt
import statistics
from pathlib import Path

from . import rules

DATA = Path(__file__).resolve().parents[2] / "data"
FIRST_DECISION, LAST_DECISION = 12, 60


def read_csv(name, data=DATA):
    with open(data / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(data=DATA) -> dict:
    trends = {r["past_trend"]: {"kind": r["later_course"], "half": r["half"], "posts": [],
                                "search": [], "sales": []}
              for r in read_csv("past_trends.csv", data)}
    for r in read_csv("past_weekly.csv", data):
        t = trends[r["past_trend"]]
        week = dt.date.fromisoformat(r["week"])
        arrived = dt.date.fromisoformat(r["posts_arrived"])
        t["posts"].append({"week": week, "arrived": arrived, "people": int(r["people"]),
                           "site": int(r["site_total"]),
                           "ly_people": int(r["people_last_year"]),
                           "ly_site": int(r["site_total_last_year"])})
        t["search"].append({"week": week, "arrived": arrived, "trend": int(r["search_trend"]),
                            "word": int(r["search_word"])})
        t["sales"].append({"week": week, "arrived": dt.date.fromisoformat(r["sales_arrived"]),
                           "units": float(r["units_per_store"])})
    return trends


def measured_in_week(t, i):
    """What the Monday after week i knew."""
    as_of = t["posts"][i]["arrived"]
    return rules.measure(as_of, *(rules.as_known(t[k][:i + 1], as_of)
                                  for k in ("posts", "search", "sales")))


def measured(trends):
    return {tid: [measured_in_week(t, i) for i in range(FIRST_DECISION, LAST_DECISION)]
            for tid, t in trends.items()}


def extra_sales(t):
    """Units above the usual level of the item, week by week."""
    units = [r["units"] for r in t["sales"]]
    usual = statistics.median(units[:12])
    return [u - usual for u in units], usual


def still_selling(t, i):
    extra, usual = extra_sales(t)
    best = max(extra)
    return best >= 0.2 * usual and extra[min(i, len(extra) - 1)] >= 0.5 * best


def count(trends, views, level, limits, half, lead) -> dict:
    """Both mistakes of one rule, never one total."""
    sold = found = wrong = over = 0
    ahead = []
    chosen = [tid for tid, t in trends.items() if t["half"] == half]
    for tid in chosen:
        t = trends[tid]
        first = next((FIRST_DECISION + n for n, m in enumerate(views[tid])
                      if rules.passes(m, level, limits)), None)
        if t["kind"] != "sold":
            wrong += first is not None
            continue
        sold += 1
        units = [r["units"] for r in t["sales"]]
        peak = units.index(max(units))
        if first is not None and first + 1 < peak:
            found += 1
            ahead.append(peak - first - 1)
            over += not still_selling(t, first + 1 + lead)
    return {"past": len(chosen), "sold": sold, "found": found, "missed": sold - found,
            "wrong": wrong, "weeks_ahead": round(statistics.median(ahead)) if ahead else None,
            "over_by_shelf_day": over}


def onset(posts, i):
    """The first week of the present run in which people posting stood above last year."""
    above = lambda r: r["people"] / r["site"] >= 1.5 * r["ly_people"] / r["ly_site"]  # noqa: E731
    while i > 0 and above(posts[i - 1]):
        i -= 1
    return i


def shape(posts, i, n):
    people = [r["people"] for r in posts[i - n + 1:i + 1]]
    top = max(people) or 1
    return [p / top for p in people]


def similar(posts, trends, lead, cfg) -> dict:
    """Of past trends that looked like this one at the same age: how many still sold lead later."""
    n, last = cfg["weeks_compared"], len(posts) - 1
    now, age = shape(posts, last, n), last - onset(posts, last)
    alike = still = 0
    for t in trends.values():
        if t["half"] != "count":
            continue
        start = next((i for i in range(n, LAST_DECISION)
                      if all(onset(t["posts"], j) <= i for j in (i, i + 1, i + 2))
                      and onset(t["posts"], i + 2) == i), None)
        if start is None:
            continue
        gaps = []
        for at in range(start + age - cfg["age_slack"], start + age + cfg["age_slack"] + 1):
            if n - 1 <= at < len(t["posts"]):
                then = shape(t["posts"], at, n)
                gaps.append((sum(abs(a - b) for a, b in zip(now, then, strict=True)) / n, at))
        if not gaps or min(gaps)[0] > cfg["distance"]:
            continue
        alike += 1
        still += still_selling(t, min(gaps)[1] + lead)
    return {"alike": alike, "still_selling": still, "age_weeks": age,
            "enough": alike >= cfg["needed"]}
