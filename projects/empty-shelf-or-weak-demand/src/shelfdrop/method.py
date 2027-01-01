"""Loads one set of files into DuckDB, runs the rules in rules.sql and adds up the steps.

DuckDB does the work on the data. Python picks the weeks, resamples the hidden-day errors for the ranges
and turns the rows into steps that sum to the whole change, to the cent.
"""

from __future__ import annotations

import csv
import random
import re
import tempfile
from datetime import timedelta
from importlib.resources import files
from pathlib import Path

import duckdb

from .world import FIRST, NOW, PREV, PULLED, STORES, TABLES

CHOICES = {
    "eight": "the last eight weeks",
    "clean": "the last eight weeks without promotion days and empty days",
    "lastyear": "the same weeks last year",
}
DEFAULT = "clean"
STEPS = {
    "counting": "different counting",
    "shelf": "could not be bought",
    "promo": "promotion ended",
    "price": "price",
    "demand": "demand",
    "cannot": "cannot be separated",
    "rest": "not explained",
}
DRAWS = 2000


def rules() -> list[dict]:
    text = files("shelfdrop").joinpath("rules.sql").read_text()
    out = []
    for part in text.split("-- rule: ")[1:]:
        head, sql = part.split("\n", 1)
        name, title, says = (x.strip() for x in head.split("|"))
        out.append({"name": name, "title": title, "says": says, "sql": sql.strip()})
    return out


def load(rows: dict) -> duckdb.DuckDBPyConnection:
    """One database in memory with the raw files as tables. CSV is DuckDB's fast way in."""
    db = duckdb.connect(config={"threads": 2, "memory_limit": "120MB"})
    with tempfile.TemporaryDirectory() as folder:
        for table, columns in TABLES.items():
            db.execute(f"CREATE TABLE {table} ({columns})")
            if rows.get(table):
                path = Path(folder) / f"{table}.csv"
                with path.open("w", newline="") as out:
                    csv.writer(out).writerows(rows[table])
                db.execute(f"COPY {table} FROM '{path}' (HEADER false)")
    db.execute(f"SET VARIABLE pulled = DATE '{PULLED}'")
    db.execute(f"SET VARIABLE history_end = DATE '{NOW}'")
    return db


def windows(choice: str, start):
    """The days counted as normal for the four weeks that begin at start."""
    if choice == "lastyear":
        return start - timedelta(364), start - timedelta(337)
    return max(FIRST, start - timedelta(56)), start - timedelta(1)


def run(db, choice: str, periods: list | None = None, hidden: list | None = None) -> None:
    """Run every rule for one choice of normal weeks. Without periods: the two compared four weeks."""
    if choice not in CHOICES:
        raise ValueError(choice)
    for rule in re.findall(r"CREATE TABLE (\w+)", files("shelfdrop").joinpath("rules.sql").read_text()):
        db.execute(f"DROP TABLE IF EXISTS {rule}")
    db.execute(f"SET VARIABLE clean_only = {'false' if choice == 'eight' else 'true'}")
    db.execute(f"SET VARIABLE days_needed = {28 if choice == 'lastyear' else 56}")
    db.execute("CREATE OR REPLACE TABLE report_periods (period VARCHAR, start DATE)")
    db.executemany("INSERT INTO report_periods VALUES (?, ?)", [("prev", PREV), ("now", NOW)])
    db.execute("CREATE OR REPLACE TABLE periods (period VARCHAR, w VARCHAR, s VARCHAR, sku VARCHAR, start DATE, "
               "normal_from DATE, normal_to DATE)")
    db.execute("CREATE OR REPLACE TABLE hidden (period VARCHAR, d DATE)")
    if periods is None:
        # Both compared periods are judged against the same normal weeks, except "last year", which moves with them.
        for name, start in (("prev", PREV), ("now", NOW)):
            lo, hi = windows(choice, start if choice == "lastyear" else NOW)
            db.execute("INSERT INTO periods SELECT ?, w, NULL, NULL, ?, ?, ? FROM (SELECT DISTINCT w FROM products)",
                       [name, start, lo, hi])
    else:
        _insert(db, "periods", periods)
        _insert(db, "hidden", hidden)
    wanted = None if periods is None else {"refunds_to_come", "kept_orders", "shoppers_price",
                                           "what_was_on_the_shelf", "promotion_lift", "price_response",
                                           "normal_week", "same_four_weeks", "demand_level"}
    for rule in rules():
        if wanted is None or rule["name"] in wanted:
            db.execute(rule["sql"])


def _insert(db, table: str, values: list) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rows.csv"
        with path.open("w", newline="") as out:
            csv.writer(out).writerows(values)
        db.execute(f"COPY {table} FROM '{path}' (HEADER false, NULLSTR '')")


def dicts(db, sql: str, params=None) -> list[dict]:
    result = db.execute(sql, params or [])
    names = [c[0] for c in result.description]
    return [dict(zip(names, row, strict=True)) for row in result.fetchall()]


def _spread(amounts: list[float], pool: list[float], rng: random.Random, sign: float = 1.0):
    """How far a sum of estimates may be off, drawing each one's error from the hidden-day test. No curve assumed."""
    amounts = [a for a in amounts if a]
    if not amounts:
        return 0.0, 0.0
    off = sorted(sign * sum(a * (rng.choice(pool) - 1) for a in amounts) for _ in range(DRAWS))
    return off[int(DRAWS * 0.05)], off[int(DRAWS * 0.95)]


def _store(s: str, parts: list[dict], before: float, after: float) -> dict:
    """One store's change as its report shows it, beside the same change counted the one way."""
    mine = [p for p in parts if p["s"] == s]
    return {"s": s, "reported_before": before, "reported_after": after,
            "counted_before": sum(p["before"] for p in mine), "counted_after": sum(p["after"] for p in mine)}


def results(db, errors: dict) -> dict:
    """The steps per world, from the tables run() left behind. errors: the two pools of the hidden-day test."""
    parts = dicts(db, "SELECT * FROM steps ORDER BY w, s, sku")
    by_store = {(r["w"], r["s"], r["period"]): r["usd"] for r in dicts(db, "SELECT * FROM as_reported")}
    reported: dict = {}
    for (w, _, period), usd in by_store.items():
        reported[w, period] = reported.get((w, period), 0) + usd
    to_come = {r["w"]: r["usd"] for r in dicts(
        db, "SELECT w, sum(usd_to_come) AS usd FROM video_kept k, report_periods p "
            "WHERE k.d BETWEEN p.start AND p.start + 27 GROUP BY w")}
    out = {}
    for w in sorted({p["w"] for p in parts}):
        mine = [p for p in parts if p["w"] == w]
        known = [p for p in mine if p["why"] is None]
        rng = random.Random(f"{w}-ranges")
        cents = lambda x: round(x * 100)  # noqa: E731
        start, end = cents(reported[w, "prev"]), cents(reported[w, "now"])
        change = sum(cents(p["after"]) - cents(p["before"]) for p in mine)
        amount = {"counting": (end - start) - change}
        for key in ("shelf", "promo", "price", "demand"):
            amount[key] = cents(sum(p[key] for p in known))
        amount["cannot"] = sum(cents(p["after"]) - cents(p["before"]) for p in mine if p["why"])
        amount["rest"] = change - sum(amount[k] for k in ("shelf", "promo", "price", "demand", "cannot"))

        block, week = errors["block"], errors["week"]
        spread = {
            "counting": (-0.25 * to_come.get(w, 0), 0.25 * to_come.get(w, 0)),
            "shelf": _spread([p["lost_after"] for p in known] + [-p["lost_before"] for p in known], block, rng, -1),
            "promo": _spread([p["promo"] for p in known], block, rng),
            "price": _spread([p["price"] for p in known], block, rng),
            # Demand is a difference of two levels, so the error is that of the level, week by week.
            "demand": _spread([p["expected_after"] / 4 for p in known] * 4
                              + [-p["expected_before"] / 4 for p in known] * 4, week, rng),
        }
        steps = []
        for key, label in STEPS.items():
            low = high = None
            if key in spread:
                a, b = spread[key]
                low, high = (amount[key] + cents(a)) / 100, (amount[key] + cents(b)) / 100
            steps.append({"key": key, "label": label, "usd": amount[key] / 100, "low": low, "high": high})
        out[w] = {"before": start / 100, "after": end / 100, "steps": steps, "parts": mine,
                  "comparable_before": sum(cents(p["before"]) for p in mine) / 100,
                  "to_come": to_come.get(w, 0.0),
                  "stores": [_store(s, mine, by_store[w, s, "prev"], by_store[w, s, "now"])
                             for s in STORES if (w, s, "prev") in by_store]}
    return out
