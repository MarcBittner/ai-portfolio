"""Seeded synthetic marketing data for three fictional clients, in one normalized table."""

from __future__ import annotations

import random
import sqlite3
from functools import lru_cache

CLIENTS = {
    "northwind": "Northwind Outfitters",
    "bluepeak": "Bluepeak Home",
    "juniper": "Juniper & Co",
}
SOURCES = {
    "search_ads": "Search ads",
    "social_ads": "Social ads",
    "web_analytics": "Web analytics",
    "commerce": "Commerce orders",
}
DAYS = 56
TODAY = DAYS - 1
ON_TIME_HOUR = 7

SCENARIOS = {
    "units": "Social ad spend jumps overnight",
    "duplicate": "Revenue doubles",
    "late": "Web traffic collapses",
    "schema": "Search campaigns vanish from reports",
    "real": "Social spend more than doubles",
    "unexplained": "Sessions fall, nothing else does",
    "healthy": "An ordinary morning",
}
TRUTH = {
    "units": ("fault", "social_ads"),
    "duplicate": ("fault", "commerce"),
    "late": ("fault", "web_analytics"),
    "schema": ("fault", "search_ads"),
    "real": ("real_change", None),
    "unexplained": ("unexplained", None),
    "healthy": ("healthy", None),
}

_WEEK = (1.0, 1.05, 1.08, 1.04, 0.98, 0.82, 0.86)


def rows_for(client: str, scenario: str, seed: int = 0) -> list[tuple]:
    rng = random.Random(f"{client}:{seed}")
    size = {"northwind": 1.0, "bluepeak": 0.6, "juniper": 1.7}[client]
    out: list[tuple] = []
    for day in range(DAYS):
        season = _WEEK[day % 7]
        for source in SOURCES:
            late_day = day < TODAY and rng.random() < 0.025
            hour = rng.randint(9, 13) if late_day else rng.randint(3, 6)
            for i in range(20):
                noise = season * size * rng.uniform(0.9, 1.1)
                spend = impressions = clicks = sessions = orders = revenue = 0.0
                if source.endswith("_ads"):
                    clicks = round(120 * noise)
                    spend = round(clicks * 1.4 * rng.uniform(0.95, 1.05), 2)
                    impressions = clicks * 45
                elif source == "web_analytics":
                    sessions = round(300 * noise)
                else:
                    orders = round(6 * noise)
                    revenue = round(orders * 82 * rng.uniform(0.95, 1.05), 2)
                campaign = f"cmp-{i % 8:02d}"
                row_id = f"{source}:{day}:{i}"
                row = [client, source, day, row_id, campaign, spend, impressions, clicks,
                       sessions, orders, revenue, hour]
                if day == TODAY:
                    out.extend(_inject(row, scenario, i))
                else:
                    out.append(tuple(row))
    return out


def _inject(row: list, scenario: str, i: int) -> list[tuple]:
    source = row[1]
    if scenario == "units" and source == "social_ads":
        row[5] = round(row[5] * 100, 2)
    elif scenario == "duplicate" and source == "commerce":
        return [tuple(row), tuple(row)]
    elif scenario == "late" and source == "web_analytics":
        row[11] = 11
        if i >= 4:
            return []
    elif scenario == "schema" and source == "search_ads" and i % 10 != 0:
        row[4] = None
    elif scenario == "real":
        if source == "social_ads":
            row[5], row[6], row[7] = round(row[5] * 2.3, 2), row[6] * 2.2, row[7] * 2.1
        elif source == "web_analytics":
            row[8] = round(row[8] * 1.6)
        elif source == "commerce":
            row[9], row[10] = round(row[9] * 1.45), round(row[10] * 1.45, 2)
    elif scenario == "unexplained" and source == "web_analytics":
        row[8] = round(row[8] * 0.55)
    return [tuple(row)]


@lru_cache(maxsize=64)
def warehouse(client: str, scenario: str, seed: int = 0) -> sqlite3.Connection:
    """One database per client: a query cannot reach another tenant's rows."""
    if client not in CLIENTS or scenario not in SCENARIOS:
        raise KeyError(f"unknown client or scenario: {client}/{scenario}")
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute(
        "create table facts(client_id text, source text, day int, row_id text, campaign_id text,"
        " spend real, impressions real, clicks real, sessions real, orders real, revenue real,"
        " loaded_hour int)"
    )
    db.executemany("insert into facts values (?,?,?,?,?,?,?,?,?,?,?,?)",
                   rows_for(client, scenario, seed))
    db.execute("pragma query_only = on")
    return db
