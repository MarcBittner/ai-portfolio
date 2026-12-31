"""Made-up data from a seeded generator. An item is a number, a group and six input values."""

import sqlite3

import numpy as np

PROJECTS = {"a": "Project A", "b": "Project B", "c": "Project C"}
GROUPS = ("Group 1", "Group 2", "Group 3", "Group 4")
N_INPUTS = 6
UNIT, OTHER_UNIT = "units", "milli-units"
# share of each group in past data and in the project's later measurements; Group 4 is new work
PAST_MIX = {"a": (0.4, 0.35, 0.25, 0.0), "b": (0.34, 0.33, 0.33, 0.0), "c": (0.45, 0.3, 0.2, 0.05)}
LATER_MIX = {"a": (0.3, 0.25, 0.2, 0.25), "b": (0.34, 0.33, 0.33, 0.0), "c": (0.15, 0.15, 0.2, 0.5)}
NOISE = {"a": 0.35, "b": 0.3, "c": 0.45}
SEED = {"a": 11, "b": 23, "c": 37}


def _items(rng, key, mix, n, noise):
    group = rng.choice(4, size=n, p=mix)
    x = rng.normal(0, 1, (n, N_INPUTS))
    x[:, 0] += 0.6 * (group == 1) - 0.4 * (group == 2) + 1.6 * (group == 3)
    tilt = {"a": 0.0, "b": 0.3, "c": -0.3}[key]
    y = (5.0 + 0.9 * x[:, 0] - (0.6 - tilt) * x[:, 1] + 0.5 * x[:, 2] * x[:, 3]
         + 0.7 * np.tanh(2 * x[:, 4]) + 0.35 * (group == 1) - 0.3 * (group == 2))
    y = y - 1.3 * (group == 3) * (1 + x[:, 1])
    return x, group, y + rng.normal(0, noise, n)


def past(key):
    return _items(np.random.default_rng(SEED[key]), key, PAST_MIX[key], 320, NOISE[key])


def benchmark():
    return _items(np.random.default_rng(999), "a", (0.25, 0.25, 0.25, 0.25), 120, 0.3)


def raw_rows(key):
    """The project's later measurements as they arrived, with the faults a real export has."""
    rng = np.random.default_rng(SEED[key] + 1000)
    x, group, y = _items(rng, key, LATER_MIX[key], 72, NOISE[key])
    rows = [{"item": f"Item {i + 1:03d}", "group": GROUPS[group[i]], "x": x[i].tolist(),
             "value": round(float(y[i]), 3), "unit": UNIT} for i in range(72)]
    picks = rng.choice(72, size=10, replace=False)
    for i in picks[:3]:
        rows[i]["value"] = None
    for i in picks[3:6]:
        rows[i]["value"] = round(rows[i]["value"] * 1000, 1)
        rows[i]["unit"] = OTHER_UNIT
    for i in picks[6:]:
        rows.append(dict(rows[i], value=round(rows[i]["value"] + float(rng.normal(0, NOISE[key])), 3)))
    for n, row in enumerate(rows, 1):
        row["row"] = n
    return rows


RULES_SQL = """
SELECT row,
       CASE
         WHEN value IS NULL THEN 'missing measurement'
         WHEN unit <> 'units' THEN 'different unit'
         WHEN ROW_NUMBER() OVER (PARTITION BY item ORDER BY row) > 1 THEN 'duplicate'
       END AS reason
FROM measurement
ORDER BY row
"""


def reasons(rows):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE measurement (row INTEGER, item TEXT, value REAL, unit TEXT)")
    db.executemany("INSERT INTO measurement VALUES (?, ?, ?, ?)",
                   [(r["row"], r["item"], r["value"], r["unit"]) for r in rows])
    out = {row: reason for row, reason in db.execute(RULES_SQL) if reason}
    db.close()
    return out
