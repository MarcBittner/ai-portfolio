"""Reads the sales table through features.sql and says when each input is known."""

import datetime as dt
from pathlib import Path

import numpy as np

SQL = (Path(__file__).parent / "features.sql").read_text()

# The moment each input is known. Only "listed" inputs may reach a model.
KNOWN_AT = {
    "kind": "listed", "model_line": "listed", "age_years": "listed", "miles": "listed", "grade": "listed",
    "drive": "listed", "region": "listed", "seller_type": "listed", "warning_lights": "listed",
    "body_damage": "listed", "mechanical_damage": "listed", "frame_damage": "listed", "trim": "listed",
    "bids": "during the sale", "highest_bid": "during the sale",
}
INPUTS = ["kind", "model_line", "age_years", "miles", "grade", "drive", "region", "seller_type", "warning_lights",
          "body_damage", "mechanical_damage", "frame_damage"]
TEXT_INPUTS = ["kind", "model_line", "drive", "region", "seller_type"]
LABELS = ["sale_id", "car_key", "sold_on", "seller", "price"]

CUT = dt.date(2026, 11, 30)
FIRST_MONTH = (2024, 12)


def late_inputs(columns):
    return [c for c in columns if KNOWN_AT.get(c) != "listed"]


def read(con, since, until, held_from=None, sql=SQL):
    """Sales in [since, until) as columns. held_from=None keeps cars that sell again later (the test cars)."""
    never = "9999-01-01"
    cursor = con.execute(sql, {"since": str(since), "until": str(until), "held_from": str(held_from or never)})
    names = [d[0] for d in cursor.description]
    late = late_inputs([n for n in names if n not in LABELS])
    if late:
        raise ValueError(f"known only after the sale has started: {', '.join(late)}")
    columns = list(zip(*cursor.fetchall(), strict=True)) or [()] * len(names)
    data = {name: np.array(values) for name, values in zip(names, columns, strict=True)}
    dates = [dt.date.fromisoformat(d) for d in data["sold_on"]]
    # A month cut short by `until` is too thin for a level of its own, so it counts with the month before.
    newest = month_of(until - dt.timedelta(20))
    data["month"] = np.array([min(month_of(d), newest) for d in dates])
    data["days_old"] = np.array([(until - d).days for d in dates])
    return data


def month_of(day):
    return (day.year - FIRST_MONTH[0]) * 12 + day.month - FIRST_MONTH[1]


def vocabulary(data):
    return {name: sorted(set(data[name].tolist())) for name in TEXT_INPUTS}


def matrix(data, words, inputs=INPUTS):
    columns = []
    for name in inputs:
        if name in TEXT_INPUTS:
            code = {w: i for i, w in enumerate(words[name])}
            columns.append([code.get(v, -1) for v in data[name].tolist()])
        else:
            columns.append(data[name])
    return np.column_stack([np.asarray(c, dtype=float) for c in columns])
