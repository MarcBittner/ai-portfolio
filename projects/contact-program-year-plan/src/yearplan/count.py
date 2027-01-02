"""Runs the finder and the plan over the practice colleges and compares with their true lists.

Only this file reads data/truth. Run it alone to make the count again: python -m yearplan.count
"""

import json
from pathlib import Path

import pandas as pd

from . import checker, finder, planner, records

SIX_MONTHS = "2026-07"


def true_list(path, programs):
    table = pd.read_csv(path)
    return {(p, w) for p, w in zip(table["program"], table["work"]) if p in programs}


def compare(found, truth, programs):
    raised = {(x["program"], x["work"]) for x in found["work"] + found["questions"] if x["program"] in programs}
    return len(raised & truth), len(truth - raised), len(raised - truth)


def run(data):
    data = Path(data)
    totals = {"full": [0, 0, 0], "six": [0, 0, 0]}
    colleges = plans = refused = late = real = 0
    for folder in sorted((data / "practice").iterdir()):
        rec = records.load(folder)
        table = rec["programs"]
        programs = set(table[table["contacts_for"] != ""]["program"])
        truth = true_list(data / "truth" / f"{folder.name}.csv", programs)
        found = finder.find(rec, proof_rows=False)
        short = finder.find(records.last_months(rec, SIX_MONTHS), proof_rows=False)
        for key, result in (("full", found), ("six", short)):
            totals[key] = [a + b for a, b in zip(totals[key], compare(result, truth, programs))]
        colleges += 1
        real += len(truth)
        for choice in planner.CHOICES:
            plan = planner.make(rec, choice, found)
            if plan["total_plan"] != checker.money_total(rec, plan) or checker.refusals(rec, plan):
                raise AssertionError(f"the second part does not accept college {folder.name}, {choice}")
            plans += 1
            refused += bool(plan["refused"])
            late += plan["extra_year"]
    keys = ("found", "missed", "nothing")
    return {"colleges": colleges, "real": real, "plans": plans, "refused": refused, "late": late,
            **{name: dict(zip(keys, values)) for name, values in totals.items()}}


if __name__ == "__main__":
    print(json.dumps(run(Path(__file__).resolve().parents[2] / "data"), indent=1))
