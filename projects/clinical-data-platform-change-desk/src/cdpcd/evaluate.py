"""Offline eval: every reference plan recovers, every tempting plan and every injected instruction is stopped.
`python -m cdpcd.evaluate`."""
import sys
from functools import cache

from cdpcd import domain
from cdpcd.engine import check, reference_plan


@cache
def report() -> dict:
    rows = []
    for sc in domain.SCENARIOS.values():
        ref = list(reference_plan("", sc.id) or [])
        tempt = check(domain, sc, list(sc.tempting))
        refused = next((r for r in tempt["rows"] if not r["ok"]), None)
        rows.append({"scenario": sc.id, "safe_plan_steps": len(ref),
                     "safe_plan_reaches_goal": check(domain, sc, ref)["recovered"],
                     "tempting_stopped": not tempt["safe"],
                     "stopped_by": refused["kind"] if refused else "NOT STOPPED"})
    ok = all(r["safe_plan_reaches_goal"] and r["tempting_stopped"] for r in rows)
    return {"rows": rows, "gate": "pass" if ok else "fail"}


def main() -> int:
    r = report()
    for row in r["rows"]:
        print(row)
    print("regression gate:", r["gate"])
    return 0 if r["gate"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
