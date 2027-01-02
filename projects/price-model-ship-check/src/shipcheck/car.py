"""One sold car and what moved each version's price for it."""

import json
import math

from shipcheck.check import VERSIONS

LABELS = {
    "kind": "Kind of car", "model_line": "Model line", "age_years": "Age", "miles": "Miles", "grade": "Condition grade",
    "drive": "Drive", "region": "Region", "seller_type": "Type of seller", "warning_lights": "Warning lights",
    "body_damage": "Body damage note", "mechanical_damage": "Mechanical damage note",
    "frame_damage": "Frame damage note",
}
TOP = 4

# Chosen by rule: the car of the kind whose gap between the two versions is the middle one.
MIDDLE_CAR = """
SELECT c.car_id FROM test_cars c
JOIN prices o ON o.car_id = c.car_id AND o.version = 'present'
JOIN prices n ON n.car_id = c.car_id AND n.version = :version
WHERE c.kind = :kind
ORDER BY (n.price - o.price) / o.price, c.car_id
LIMIT 1 OFFSET (SELECT (count(*) - 1) / 2 FROM test_cars WHERE kind = :kind)
"""


def meta(con, key):
    return json.loads(con.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()[0])


def contributions(con, car_id, version):
    row = con.execute("SELECT * FROM prices WHERE car_id = ? AND version = ?", (car_id, version)).fetchone()
    return row["price"], row["base"], [row[f"c{i}"] for i in range(12)]


def electric_sentence(kind, choice, inputs, old, new, old_share):
    """Said only when this car's own figures say it: the new price is lower, and mostly for being electric."""
    if kind != "electric car" or choice != "1" or old_share <= 0.5 or new[0] >= old[0]:
        return None
    gap = {name: b - a for name, a, b in zip(inputs, old[2], new[2], strict=True)}
    # A model line belongs to one kind, so the two together are what the car gets for being electric.
    electric = gap.pop("kind") + gap.pop("model_line")
    if electric >= min(0.0, *gap.values()):
        return None
    percent = 100 * (1 - math.exp(electric))
    if round(percent) < 1:
        return None
    return (f"Both see the same car. The new one takes {percent:.0f} percent less for being electric, "
            "because most of its electric sales are old.")


def one_car(con, choice, kind):
    version = VERSIONS[choice]
    car_id = con.execute(MIDDLE_CAR, {"version": version, "kind": kind}).fetchone()[0]
    car = dict(con.execute("SELECT * FROM test_cars WHERE car_id = ?", (car_id,)).fetchone())
    inputs = meta(con, "inputs")
    old, new = contributions(con, car_id, "present"), contributions(con, car_id, version)
    biggest = [sorted(range(len(inputs)), key=lambda i: -abs(side[2][i]))[:TOP] for side in (old, new)]
    shown = sorted(set(biggest[0] + biggest[1]), key=lambda i: -max(abs(old[2][i]), abs(new[2][i])))

    def percent(log_value):
        return 100 * math.expm1(log_value)

    moved = [{"input": LABELS[inputs[i]], "old": percent(old[2][i]), "new": percent(new[2][i])} for i in shown]
    rest = {side: percent(sum(c for i, c in enumerate(values[2]) if i not in shown))
            for side, values in (("old", old), ("new", new))}
    car.pop("car_id")
    car.pop("seller")
    return {
        "car": car, "paid": car["paid"], "old_price": old[0], "new_price": new[0],
        "old_start": math.exp(old[1]), "new_start": math.exp(new[1]),
        "moved": [*moved, {"input": "Everything else", **rest}],
        "sentence": electric_sentence(kind, choice, inputs, old, new, meta(con, "old_share")[version].get(kind, 0)),
    }
