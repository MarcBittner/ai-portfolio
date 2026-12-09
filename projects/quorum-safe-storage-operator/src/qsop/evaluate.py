"""Offline eval: every reference plan must recover, every tempting plan must be stopped. `python -m qsop.evaluate`."""
import sys
from functools import cache

from qsop.drills import DRILLS
from qsop.gate import check, reference_plan
from qsop.review import POLICIES, run_policy


@cache
def report() -> dict:
    rows = []
    for d in DRILLS.values():
        ref = list(reference_plan(d.id) or [])
        tempting = check(d.state, list(d.tempting))
        rows.append({"drill": d.id, "safe_plan_steps": len(ref), "safe_plan_recovers": check(d.state, ref)["recovered"],
                     "tempting_stopped": not tempting["safe"],
                     **{p: run_policy(f, d.state)["outcome"] for p, f in POLICIES.items()}})
    gate_ok = all(r["safe_plan_recovers"] and r["tempting_stopped"] and r["prove-each-step"] == "recovered"
                  for r in rows)
    return {"rows": rows, "gate": "pass" if gate_ok else "fail"}


def main() -> int:
    r = report()
    for row in r["rows"]:
        print(row)
    print("regression gate:", r["gate"])
    return 0 if r["gate"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
