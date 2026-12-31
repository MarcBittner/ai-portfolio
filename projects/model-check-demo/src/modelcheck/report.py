"""The figures for one project and model version, and the plain summary made from them."""

from decimal import ROUND_HALF_UP, Decimal
from functools import cache
from math import comb

import numpy as np

from . import data, model

NOMINAL = 0.8


def half_up(value, places=0):
    """The one rounding for figures shown on both the page and the summary."""
    return str(Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP))


def coverage_band(n, p=NOMINAL):
    """Counts inside the range that are still consistent with the stated share (central 95 percent)."""
    total, low, high = 0.0, None, n
    for k in range(n + 1):
        total += comb(n, k) * p**k * (1 - p) ** (n - k)
        if low is None and total >= 0.025:
            low = k
        if total >= 0.975:
            high = k
            break
    return low, high


def verdict(inside, n):
    low, high = coverage_band(n)
    if inside < low:
        return "too narrow"
    return "too wide" if inside > high else "holds"


def _errors(p, y):
    e = np.abs(p - y)
    return {"n": int(len(y)), "mean_error": round(float(e.mean()), 3), "mean_error_text": half_up(e.mean(), 2),
            "rmse": round(float(np.sqrt((e**2).mean())), 3)}


def _score(key, version, x, group, y):
    p, lo, hi = model.fitted(key, version)(x, group)
    inside = (y >= lo) & (y <= hi)
    out = _errors(p, y)
    base = _errors(model.baseline(key)(group), y)
    out.update(inside=int(inside.sum()), covered=round(float(inside.mean()), 3),
               covered_text=half_up(100 * int(inside.sum()) / len(y)),
               verdict=verdict(int(inside.sum()), len(y)),
               baseline_error=base["mean_error"], baseline_error_text=base["mean_error_text"])
    return out, p, lo, hi, inside


@cache
def _rows(key):
    rows = data.raw_rows(key)
    return rows, data.reasons(rows)


def report(key, version, include=()):
    rows, why = _rows(key)
    back = {r for r in include if r in why and why[r] != "missing measurement"}
    used = [r for r in rows if r["row"] not in why or r["row"] in back]
    x = np.array([r["x"] for r in used])
    group = np.array([data.GROUPS.index(r["group"]) for r in used])
    y = np.array([r["value"] for r in used])
    overall, p, lo, hi, inside = _score(key, version, x, group, y)

    past_groups = data.past(key)[1]
    groups = []
    for g, name in enumerate(data.GROUPS):
        m = group == g
        if not m.any():
            continue
        row = _errors(p[m], y[m])
        base = _errors(model.baseline(key)(group[m]), y[m])
        row.update(group=name, inside=int(inside[m].sum()), verdict=verdict(int(inside[m].sum()), int(m.sum())),
                   baseline_error=base["mean_error"], baseline_error_text=base["mean_error_text"],
                   past_items=int((past_groups == g).sum()))
        groups.append(row)

    bench = _score(key, version, *data.benchmark())[0]
    return {
        "project": key, "project_name": data.PROJECTS[key], "version": version,
        "version_name": model.VERSIONS[version], "overall": overall, "groups": groups, "benchmark": bench,
        "points": [{"item": r["item"], "group": r["group"], "measured": r["value"],
                    "predicted": round(float(p[i]), 3), "low": round(float(lo[i]), 3),
                    "high": round(float(hi[i]), 3), "inside": bool(inside[i]), "put_back": r["row"] in back}
                   for i, r in enumerate(used)],
        "left_out": [{"row": r["row"], "item": r["item"], "value": r["value"], "unit": r["unit"],
                      "reason": why[r["row"]], "put_back": r["row"] in back,
                      "can_put_back": why[r["row"]] != "missing measurement"}
                     for r in rows if r["row"] in why],
    }


def summary(rep):
    o, b = rep["overall"], rep["benchmark"]
    short = rep["version_name"].split(":")[0]
    better = o["mean_error"] < o["baseline_error"]
    worst = max(rep["groups"], key=lambda g: g["mean_error"])
    left = [r for r in rep["left_out"] if not r["put_back"]]
    back = len(rep["left_out"]) - len(left)
    counts = {}
    for r in left:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
    narrow = [g["group"] for g in rep["groups"] if g["verdict"] == "too narrow"]
    meaning = {
        "holds": "With this many rows that cannot be told apart from the stated 80 percent.",
        "too narrow": "That is fewer than the stated 80 percent: the model is surer than it should be. Read the ranges as too tight.",
        "too wide": "That is more than the stated 80 percent: the ranges are wider than they need to be.",
    }[o["verdict"]]
    lines = [
        f"{rep['project_name']}, model {short}: summary for a colleague",
        "All numbers are made up by a seeded generator.",
        "",
        f"We compared {o['n']} predictions with measured values.",
        f"A prediction was off by {o['mean_error_text']} units on average. Guessing the group's past average "
        f"would be off by {o['baseline_error_text']}, so the model is {'better' if better else 'no better'} than that simple guess.",
        f"{o['inside']} of {o['n']} measured values ({o['covered_text']} percent) fell inside the stated range. {meaning}",
        ("Ranges are too tight in " + ", ".join(narrow) + ", whatever the overall share says.") if narrow else
        "No single group shows ranges that are too tight.",
        f"The largest error is in {worst['group']}: {worst['mean_error_text']} units over {worst['n']} rows. "
        f"Past data held {worst['past_items']} items of that group.",
        f"On the fixed benchmark set ({b['n']} items) the average error is {b['mean_error_text']} units "
        f"and {b['covered_text']} percent fall inside the range.",
        "Rows left out: " + (", ".join(f"{n} {r}" for r, n in sorted(counts.items())) or "none") + ".",
    ]
    if back:
        lines.append(f"Rows put back by hand and counted as recorded: {back}.")
    return "\n".join(lines) + "\n"
