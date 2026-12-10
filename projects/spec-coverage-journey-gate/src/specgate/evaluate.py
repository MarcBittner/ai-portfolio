"""Every prepared good change must merge; every planted bad one must be refused by the check named for it."""
from __future__ import annotations

import sys

from . import gate
from .tasks import TASKS


def scorecard() -> dict:
    rows = []
    for t in TASKS:
        good = gate.judge(t, t.good_tests, t.good_code)
        rows.append({"task": t.id, "change": "good change", "expected": "merge", "ok": good["merge"],
                     "refused_by": [c["id"] for c in good["checks"] if not c["ok"]]})
        for label, (check, tests, code) in t.bad.items():
            v = gate.judge(t, tests, code)
            failed = [c["id"] for c in v["checks"] if not c["ok"]]
            rows.append({"task": t.id, "change": label, "expected": f"refuse: {gate.NAMES[check]}",
                         "ok": not v["merge"] and check in failed, "refused_by": failed})
    return {"rows": rows, "correct": sum(r["ok"] for r in rows), "total": len(rows)}


if __name__ == "__main__":
    s = scorecard()
    for r in s["rows"]:
        print("ok  " if r["ok"] else "FAIL", r["task"], "|", r["change"], "|", r["refused_by"])
    print(f'{s["correct"]}/{s["total"]}')
    sys.exit(0 if s["correct"] == s["total"] else 1)
