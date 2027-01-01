"""Hold the tool against 24 practice changes: the list made by hand, and the tests really run.

Only this file reads the list made by hand.
"""

import json
from pathlib import Path

from . import check
from .paths import ROOT, table


def hand_list():
    rows = table(ROOT / "data" / "hand_list.csv")
    return {r["Change"]: {int(t) for t in list(r.values())[1].split()} for r in rows}


def compare(called, by_hand, failed):
    return {"still_counted": sorted(by_hand - called), "for_nothing": sorted(called - by_hand),
            "failed_not_called": sorted(failed - called)}


def count(built):
    built = Path(built)
    baseline = check.records(built, "baseline")
    by_hand = hand_list()
    rows = []
    for number, expected in by_hand.items():
        case = built / "cases" / number
        run = json.loads((case / "run.json").read_text())
        decision = check.decide(case, baseline, built, gaps=False)
        called = {r["test"] for r in decision["results"] if not r["counts"]}
        failed = {int(t) for t, passed in run["passed"].items() if not passed}
        rows.append({"change": int(number), "title": run["change"], "called": sorted(called),
                     "by_hand": sorted(expected), "failed": sorted(failed), **compare(called, expected, failed)})

    def total(key):
        return sum(len(r[key]) for r in rows)

    return {"cases": len(rows), "results": len(baseline), "everything": len(rows) * len(baseline),
            "ours": total("called"), "still_counted": total("still_counted"), "for_nothing": total("for_nothing"),
            "cases_with_a_failure": sum(bool(r["failed"]) for r in rows), "real_failures": total("failed"),
            "failed_not_called": [{"change": r["change"], "test": t} for r in rows for t in r["failed_not_called"]],
            "rows": rows}
