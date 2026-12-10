"""Labelled cases for the rules, run without a model. Exits 1 below the gate."""

import sys

from . import check
from .data import SITES

CO = "CHANGE ORDER T\nDrywall, 5/8 in | 100 sheets | 10\nConduit, EMT | 200 lf | 5"
FULL = "01/01 Hung 100 sheets of drywall.\n01/01 Ran 200 lf of EMT."


def _site(key):
    return SITES[key]["change_order"], SITES[key]["daily_log"]


# (name, change order, log, expected findings as (check, change order lines, log lines))
CASES = [
    ("matches exactly", CO, FULL, []),
    ("clean sample site", *_site("ridge"), []),
    ("built more than ordered", CO, FULL + "\n01/02 Hung 12 sheets of drywall.", [("OVER_QUANTITY", (2,), (1, 3))]),
    ("billed more than built", CO, "01/01 Hung 70 sheets of drywall.\n01/01 Ran 200 lf of EMT.",
     [("UNDER_QUANTITY", (2,), (1,))]),
    ("nothing in the log", CO, "01/01 Hung 100 sheets of drywall.", [("NO_EVIDENCE", (3,), ())]),
    ("delivery is not installation", CO, FULL + "\n01/02 Delivered 50 sheets of drywall.", []),
    ("same entry twice", CO, FULL + "\n01/01 Ran 200 lf of EMT.", [("DUPLICATE_ENTRY", (), (3,))]),
    ("wrong unit", CO, FULL + "\n01/02 Drywall crew covered 40 lf.", [("UNIT_MISMATCH", (2,), (3,))]),
    ("no quantity", CO, FULL + "\n01/02 More drywall hung upstairs.", [("NO_QUANTITY", (2,), (3,))]),
    ("work not on the order", CO, FULL + "\n01/02 Set 30 lf of guardrail.", [("NOT_ON_CHANGE_ORDER", (), (3,))]),
    ("entry names no material", CO, FULL + "\n01/02 Put up 5 boards.", [("UNREAD_LINE", (), (3,))]),
    ("sample site with mismatches", *_site("harbor"), [
        ("OVER_QUANTITY", (2,), (1, 5)),
        ("UNDER_QUANTITY", (3,), (2, 6)),
        ("NO_EVIDENCE", (5,), ()),
        ("DUPLICATE_ENTRY", (), (7,)),
        ("NO_QUANTITY", (5,), (8,)),
        ("NOT_ON_CHANGE_ORDER", (), (9,)),
    ]),
]
GATE = {"recall": 1.0, "precision": 1.0, "source_lines": 1.0}


def run(disabled: tuple = ()) -> dict:
    expected = found = hit = sourced = 0
    cases = []
    for name, co, log, want in CASES:
        got = check.run(co, log, use_model=False, disabled=disabled)["findings"]
        got_keys = [(f["check"], tuple(f["co_lines"]), tuple(f["log_lines"])) for f in got]
        want_checks = sorted(w[0] for w in want)
        got_checks = sorted(g[0] for g in got_keys)
        pool = list(got_checks)
        for c in want_checks:
            if c in pool:
                pool.remove(c)
                hit += 1
        expected += len(want)
        found += len(got)
        sourced += sum(w in got_keys for w in want)
        cases.append({"case": name, "expected": want_checks, "found": got_checks, "ok": sorted(got_keys) == sorted(want)})
    metrics = {
        "recall": hit / expected,
        "precision": hit / found if found else 0.0,
        "source_lines": sourced / expected,
    }
    failed = [k for k, v in GATE.items() if metrics[k] < v]
    return {"metrics": metrics, "gate": GATE, "failed": failed, "passed": not failed, "cases": cases}


if __name__ == "__main__":
    off = tuple(a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--disable="))
    out = run(off)
    for c in out["cases"]:
        print("ok  " if c["ok"] else "FAIL", c["case"])
    print(out["metrics"], "PASS" if out["passed"] else f"GATE FAILED: {out['failed']}")
    sys.exit(0 if out["passed"] else 1)
