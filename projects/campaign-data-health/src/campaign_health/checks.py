"""Data tests, anomaly detection and the publish verdict. Code decides; no model is involved."""

from __future__ import annotations

import sqlite3
from statistics import median

from .data import ON_TIME_HOUR, SOURCES, TODAY

METRICS = {"spend": "Ad spend ($)", "clicks": "Ad clicks", "sessions": "Sessions",
           "revenue": "Revenue ($)"}
Z_LIMIT = 4.0
MOVE_LIMIT = 0.25

TESTS = {
    "unique_row_id": (
        "No row is loaded twice",
        "select count(*) - count(distinct row_id) from facts where source = :s and day = :d",
        "duplicate rows",
    ),
    "not_null_campaign_id": (
        "Every row has a campaign id",
        "select avg(campaign_id is null) from facts where source = :s and day = :d",
        "share of rows without one",
    ),
    "freshness": (
        f"Loaded by {ON_TIME_HOUR:02d}:00",
        "select coalesce(max(loaded_hour), 24) from facts where source = :s and day = :d",
        "hour of last load",
    ),
    "row_volume": (
        "Row count is near the usual",
        "select count(*) * 1.0 / (select count(*) / 4.0 from facts where source = :s"
        " and day in (:d-7, :d-14, :d-21, :d-28)) from facts where source = :s and day = :d",
        "of usual rows",
    ),
    "unit_cost": (
        "Cost per click is in its usual range",
        "with c as (select day, sum(spend) / nullif(sum(clicks), 0) v from facts"
        " where source = :s group by day)"
        " select (select v from c where day = :d) / (select avg(v) from c where day < :d)",
        "times the usual cost per click",
    ),
}


def _passes(name: str, value: float) -> bool:
    return {
        "unique_row_id": value == 0,
        "not_null_campaign_id": value <= 0.02,
        "freshness": value <= ON_TIME_HOUR,
        "row_volume": value >= 0.8,
        "unit_cost": 0.5 <= value <= 2.0,
    }[name]


def run_tests(db: sqlite3.Connection, day: int = TODAY) -> list[dict]:
    results = []
    for source in SOURCES:
        for name, (title, sql, unit) in TESTS.items():
            if name == "unit_cost" and not source.endswith("_ads"):
                continue
            value = db.execute(sql, {"s": source, "d": day}).fetchone()[0]
            value = round(float(value or 0), 3)
            results.append({"id": f"{source}.{name}", "source": source, "test": name,
                            "title": title, "value": value, "unit": unit,
                            "passed": _passes(name, value),
                            "sql": " ".join(sql.split()).replace(":s", f"'{source}'")
                            .replace(":d", str(day))})
    return results


def series(db: sqlite3.Connection, metric: str, source: str | None = None) -> list[float]:
    if metric not in METRICS or (source is not None and source not in SOURCES):
        raise KeyError(f"unknown metric or source: {metric}/{source}")
    where, args = ("where source = ?", (source,)) if source else ("", ())
    got = dict(db.execute(f"select day, sum({metric}) from facts {where} group by day", args))
    return [round(got.get(d, 0.0), 2) for d in range(TODAY + 1)]


def expected(values: list[float], day: int) -> float:
    return median(values[day - 7 * k] for k in (1, 2, 3, 4))


def anomalies(db: sqlite3.Connection) -> list[dict]:
    out = []
    for metric, label in METRICS.items():
        values = series(db, metric)
        past = [values[d] / expected(values, d) for d in range(28, TODAY)]
        mid = median(past)
        spread = max(1.4826 * median(abs(r - mid) for r in past), 0.01)
        base = expected(values, TODAY)
        ratio = values[TODAY] / base
        z = (ratio - mid) / spread
        out.append({"id": f"anomaly.{metric}", "metric": metric, "label": label,
                    "actual": round(values[TODAY]), "expected": round(base),
                    "ratio": round(ratio, 2), "z": round(z, 1),
                    "flagged": abs(z) > Z_LIMIT and abs(ratio - 1) > MOVE_LIMIT})
    return out


CAUSES = {
    "unit_cost": "spend arrived in a different unit (cents read as dollars)",
    "unique_row_id": "the loader replayed a batch without de-duplicating",
    "not_null_campaign_id": "the source changed its schema and campaign ids are empty",
    "freshness": "the export is late, so the day is only partly loaded",
    "row_volume": "the day is only partly loaded",
}
# most specific first: a late load also fails row_volume
_PRIORITY = ("unit_cost", "unique_row_id", "not_null_campaign_id", "freshness", "row_volume")


def _corroborated(by: dict[str, dict]) -> bool:
    """A real change shows up in more than one independent system."""
    flagged = [a for a in by.values() if a["flagged"]]
    up = all(a["ratio"] > 1 for a in flagged)
    down = all(a["ratio"] < 1 for a in flagged)
    ads = by["spend"]["flagged"] or by["clicks"]["flagged"]
    downstream = by["sessions"]["flagged"] or by["revenue"]["flagged"]
    return (up or down) and ads and downstream


def verdict(db: sqlite3.Connection) -> dict:
    tests = run_tests(db)
    moves = anomalies(db)
    failed = [t for t in tests if not t["passed"]]
    flagged = [a for a in moves if a["flagged"]]
    if failed:
        first = min(failed, key=lambda t: _PRIORITY.index(t["test"]))
        held = sorted({t["source"] for t in failed})
        out = {"verdict": "fault", "source": first["source"], "held": held,
               "headline": f"Do not publish: {SOURCES[first['source']].lower()} data is wrong",
               "cause": CAUSES[first["test"]],
               "action": f"Hold {', '.join(held)} out of client reports, reload, re-test",
               "evidence": [t["id"] for t in failed] + [a["id"] for a in flagged]}
    elif flagged and _corroborated({a["metric"]: a for a in moves}):
        out = {"verdict": "real_change", "source": None, "held": [],
               "headline": "The change is real: publish, with an explanation",
               "cause": "ads, site and orders moved together and every data test passes",
               "action": "Publish the report with a note to the account team",
               "evidence": [a["id"] for a in flagged]}
    elif flagged:
        out = {"verdict": "unexplained", "source": None, "held": [],
               "headline": "Not sure: an analyst should look before this is published",
               "cause": "data tests pass but no other system confirms the move"
                        " (a tracking tag is one thing to check)",
               "action": "Route to an analyst; keep yesterday's report live",
               "evidence": [a["id"] for a in flagged]}
    else:
        out = {"verdict": "healthy", "source": None, "held": [],
               "headline": "All clear: publish",
               "cause": "every data test passes and every metric is within its usual range",
               "action": "Publish the report", "evidence": []}
    return out | {"tests": tests, "anomalies": moves}


def forecast(db: sqlite3.Connection, held: list[str], horizon: int = 14) -> list[dict]:
    """Next-fortnight projection, with and without trusting today's held data."""
    out = []
    for metric, label in METRICS.items():
        values = series(db, metric)
        clean = list(values)
        for source in held:
            part = series(db, metric, source)
            clean[TODAY] += expected(part, TODAY) - part[TODAY]

        def project(v: list[float]) -> int:
            level = sum(v[-7:]) / sum(expected(v, d) for d in range(TODAY - 6, TODAY + 1))
            level = 0.5 * level + 0.5 * v[TODAY] / expected(v, TODAY)
            return round(level * sum(expected(v, TODAY - 6 + d % 7) for d in range(horizon)))

        out.append({"metric": metric, "label": label, "trusting_all": project(values),
                    "excluding_held": project(clean)})
    return out


def slo(db: sqlite3.Connection, target: float = 0.95) -> list[dict]:
    out = []
    for source, label in SOURCES.items():
        hours = db.execute(
            "select max(loaded_hour) from facts where source = ? group by day", (source,)
        ).fetchall()
        late = sum(h[0] > ON_TIME_HOUR for h in hours)
        budget = (1 - target) * len(hours)
        out.append({"source": source, "label": label, "days": len(hours), "late_days": late,
                    "on_time": round(1 - late / len(hours), 3), "target": target,
                    "budget_left": round((budget - late) / budget, 2)})
    return out
