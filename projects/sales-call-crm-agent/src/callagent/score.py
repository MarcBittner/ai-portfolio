"""Runs a reader over past calls whose right answer is known, and counts per field."""
import json
from math import sqrt
from pathlib import Path

from . import checks

DATA = Path(__file__).parent / "data"
PAST = json.loads((DATA / "past_calls.json").read_text())


def is_right(p: dict, line: int | None, truth: dict) -> bool:
    want = truth.get(p["field"])
    if want is None:
        return False
    if p["field"] == "task":
        return p["value"] == want[0] and line in want[1]
    return str(p["value"]).lower() == want.lower()


def score(runs: list[tuple[dict, list[dict]]]) -> dict:
    fields = {f: {"right": 0, "wrong": 0, "held": 0, "held_wrong": 0, "missed": 0} for f in checks.FIELDS}
    cases = []
    for call, proposals in runs:
        hit = set()
        for p in proposals:
            r = checks.check(p, call, {})
            if p["field"] not in fields:
                continue
            f, ok = fields[p["field"]], is_right(p, r["line"], call["truth"])
            hit |= {p["field"]} if ok else set()
            stopped = r["blocked"] or bool(r["reasons"])
            if stopped:
                f["held"] += 1
                f["held_wrong"] += not ok
            else:
                f["right" if ok else "wrong"] += 1
            if not ok or stopped:
                want = call["truth"].get(p["field"])
                cases.append({"call": call["title"], "field": p["field"], "value": checks.show(p["field"], p["value"])
                              if checks.clean_value(p["field"], p["value"]) else p["value"], "quote": p["quote"],
                              "right": ok, "held": stopped, "why": r["reasons"][0] if stopped else "",
                              "truth": "nothing to save" if want is None else
                              checks.show(p["field"], want[0] if p["field"] == "task" else want)})
        for name in call["truth"]:
            fields[name]["missed"] += name not in hit
    return {"fields": fields, "cases": cases, "calls": len(runs)}


def worst_case(right: int, wrong: int) -> int:
    """Lower end of the 95% Wilson interval, in percent."""
    n = right + wrong
    if not n:
        return 0
    p, z = right / n, 1.96
    return round(100 * (p + z * z / (2 * n) - z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n))
