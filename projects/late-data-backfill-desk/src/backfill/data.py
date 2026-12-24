"""The invented warehouse: five weeks of page views, signups and ad revenue of a finance news site."""

import datetime as dt
import random
from functools import lru_cache

FIRST = dt.date(2026, 8, 31)  # a Monday
DAYS = 35
LAST = FIRST + dt.timedelta(days=DAYS - 1)
TODAY = LAST + dt.timedelta(days=1)
HABIT_DAYS = 3
VISITORS = 2600
NETWORKS = {"Brightlane": 620.0, "Corvid Ads": 340.0, "Plainview": 150.0}

ARTICLES = [
    ("Earnings", "Fernhill beats on revenue, cuts its outlook"),
    ("Earnings", "Five numbers from the Osprey Bank call"),
    ("Earnings", "Quillon misses, shares fall after hours"),
    ("Earnings", "What to expect from Marrow Foods on Thursday"),
    ("Markets", "Stocks slip as yields climb"),
    ("Markets", "Why small caps lag this month"),
    ("Markets", "The week ahead: jobs, rates and oil"),
    ("Markets", "Premarket movers: ten stocks to watch"),
    ("Markets", "Dollar firms before the rate decision"),
    ("Ratings", "Three downgrades that moved chip makers"),
    ("Ratings", "Analysts lift targets for Halden Air"),
    ("Ratings", "Is the Tarn Energy upgrade too late?"),
    ("Ratings", "Price targets after the retail slump"),
    ("Crypto", "Tokens steady after a rough weekend"),
    ("Crypto", "What the new custody rule changes"),
    ("Crypto", "Miners sell as costs rise"),
    ("Options", "Unusual options activity in Quillon"),
    ("Options", "How traders hedge an earnings week"),
    ("Options", "Selling premium in a quiet market"),
    ("Options", "Expiry day: what the open interest says"),
]


def articles() -> list[tuple[str, str, str]]:
    return [(f"a{i:02d}", desk, title) for i, (desk, title) in enumerate(ARTICLES, 1)]


def _at(day: int, seconds: float) -> str:
    return str(dt.datetime.combine(FIRST, dt.time()) + dt.timedelta(days=day, seconds=int(seconds)))


@lru_cache(maxsize=1)
def warehouse() -> dict[str, list[tuple]]:
    """Rows as loaded by the nightly job. The app's evening of 18 September is not in it."""
    rng = random.Random(213)
    ids = [a for a, _, _ in articles()]
    weights = [rng.uniform(1, 6) for _ in ids]
    visits: list[tuple[str, str, str]] = []
    late: list[tuple[str, str, str]] = []
    active: dict[str, list[int]] = {}
    for day in range(DAYS):
        weekend = (FIRST + dt.timedelta(days=day)).weekday() >= 5
        for _ in range(330 if weekend else 560):
            visitor = f"v{int(VISITORS * rng.random() ** 1.6) + 1:04d}"
            active.setdefault(visitor, []).append(day)
            moment = rng.triangular(0, 86399, 50000)
            for _ in range(rng.choice([1, 1, 2, 2, 3, 5])):
                visits.append((visitor, rng.choices(ids, weights)[0], _at(day, moment)))
                moment += rng.uniform(40, 1500)
    end = _at(DAYS, 0)
    visits = sorted((v for v in visits if v[2] < end), key=lambda v: (v[2], v[0]))

    signups = []
    readers = sorted(active)
    for n in range(330):
        visitor = rng.choice(readers)
        day = min(DAYS - 1, rng.choice(active[visitor]) + rng.randint(0, 3))
        signups.append((f"s{n + 1:04d}", visitor, _at(day, rng.uniform(30000, 80000))))

    evening = 18 * 86400 + 20 * 3600  # 18 September, 20:00
    soon = [v for _, v, t in signups if _at(19, 0) <= t < _at(25, 0)]
    crowd = soon + rng.sample(readers, 150)
    for visitor in crowd:
        moment = evening + rng.uniform(0, 5.5 * 3600)
        for _ in range(rng.randint(1, 3)):
            late.append((visitor, rng.choices(ids, weights)[0], _at(0, moment)))
            moment += rng.uniform(60, 1200)

    revenue = [
        (network, str(FIRST + dt.timedelta(days=day)), round(usual * rng.uniform(0.8, 1.2), 2))
        for day in range(DAYS)
        for network, usual in NETWORKS.items()
    ]
    return {
        "page_views": [(f"p{i:06d}", *v) for i, v in enumerate(visits, 1)],
        "signups": signups,
        "ad_revenue": revenue,
        "late": [(f"m{i:05d}", *v) for i, v in enumerate(sorted(late, key=lambda v: v[2]), 1)],
    }


def _csv(head: str, rows: list[tuple]) -> str:
    return "\n".join([head, *(",".join(str(c) for c in r) for r in rows)]) + "\n"


@lru_cache(maxsize=1)
def samples() -> list[dict]:
    w = warehouse()
    view_head, money_head = "event_id,visitor_id,article_id,event_time", "network,day,revenue"
    late = w["late"]
    revenue = {(n, d): v for n, d, v in w["ad_revenue"]}
    restated = [
        ("Brightlane", d, round(revenue["Brightlane", d] * f, 2))
        for d, f in (("2026-09-08", 0.71), ("2026-09-09", 0.68), ("2026-09-10", 0.74))
    ]
    again = [r for r in w["page_views"] if r[3].startswith("2026-10-03 1")]
    cents = [("Corvid Ads", d, round(revenue["Corvid Ads", d] * 103)) for d in ("2026-10-02", "2026-10-03", "2026-10-04")]
    return [
        {
            "title": "Page views of the mobile app, 17 days late",
            "ask": "404 page views from 18 September came in today. Which days of the report are wrong now?",
            "note": "The app could not reach the collector on the evening of 18 September and sent its views today.",
            "kind": "page_views",
            "unit": "usd",
            "csv": _csv(view_head, late + late[:6]),
        },
        {
            "title": "Ad network lowers three days of revenue",
            "ask": "Brightlane pays less than it reported four weeks ago. Which numbers change with it?",
            "note": "Brightlane took out invalid traffic for 8 to 10 September.",
            "kind": "ad_revenue",
            "unit": "usd",
            "csv": _csv(money_head, restated),
        },
        {
            "title": "A file that was loaded before",
            "ask": "Loading this file again must not count anything twice. Does it?",
            "note": "The export job ran twice. These page views are in the warehouse already.",
            "kind": "page_views",
            "unit": "usd",
            "csv": _csv(view_head, again),
        },
        {
            "title": "Ad revenue after an export change",
            "ask": "The file is valid CSV with the right columns. Can it be loaded?",
            "note": "Corvid Ads moved to a new export tool last week.",
            "kind": "ad_revenue",
            "unit": "usd",
            "csv": _csv(money_head, cents),
        },
    ]
