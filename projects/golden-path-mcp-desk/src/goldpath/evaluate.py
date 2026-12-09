"""Offline eval of the built-in planner and the review gate. Exit 1 below the floors."""

from __future__ import annotations

import sys

from goldpath.agent import rule_plan
from goldpath.review import review
from goldpath.samples import EVAL_DIFFS, EVAL_REQUESTS

FLOORS = {"scaffold_service": 0.75, "review_change": 1.0, "delivery_scorecard": 0.6, "none": 1.0, "block": 0.85, "warn": 1.0, "pass": 1.0}


def run() -> dict:
    cases = [("planner", expected, rule_plan(text)["tool"], text) for text, expected in EVAL_REQUESTS]
    cases += [("review gate", expected, review(diff)["verdict"], name) for name, diff, expected in EVAL_DIFFS]
    rows = []
    for suite, label in dict.fromkeys((c[0], c[1]) for c in cases):
        group = [c for c in cases if c[:2] == (suite, label)]
        correct = sum(c[1] == c[2] for c in group)
        rows.append({"suite": suite, "class": label, "correct": correct, "total": len(group), "floor": FLOORS[label], "ok": correct / len(group) >= FLOORS[label]})
    misses = [{"suite": s, "case": case, "expected": e, "got": g} for s, e, g, case in cases if e != g]
    return {"rows": rows, "misses": misses, "passed": all(r["ok"] for r in rows)}


def main() -> int:
    report = run()
    for row in report["rows"]:
        print(f"{row['suite']:12} {row['class']:20} {row['correct']}/{row['total']}  floor {row['floor']:.2f}  {'ok' if row['ok'] else 'FAIL'}")
    for miss in report["misses"]:
        print(f"miss: {miss['suite']}: {miss['case']!r} expected {miss['expected']}, got {miss['got']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
