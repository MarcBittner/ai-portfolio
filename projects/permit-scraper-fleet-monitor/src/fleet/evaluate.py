"""Every county against every kind of change: is it caught, and is the repair exactly right?

Offline (rules writer only), so the numbers reproduce. Exit 1 on a regression.
"""

from __future__ import annotations

import sys

from . import agent, portals, scrape

CHANGES = ["none", "renamed", "dayfirst", "feecolumn", "ratelimit", "login"]


def evaluate() -> dict:
    table = []
    for change in CHANGES:
        caught = exact = escalated = 0
        for county in portals.COUNTIES:
            spec = scrape.baseline_spec(county)
            res, rows = scrape.run(county, spec, change)
            red = not scrape.passed(scrape.contract(county, res.status, rows))
            caught += red
            if not red:
                continue
            out = agent.investigate(county, spec, change, use_model=False)
            if out["proposal"]:
                _, fixed = scrape.run(county, out["proposal"]["spec"], change)
                exact += fixed == portals.records(county)
            escalated += bool(out["escalate"])
        should = 0 if change == "none" else len(portals.COUNTIES)
        table.append({"change": change, "scrapers": len(portals.COUNTIES), "should_fail": should,
                      "failed": caught, "repaired_exactly": exact, "escalated": escalated})
    ok = all(r["failed"] == r["should_fail"] and
             (r["escalated"] if r["change"] == "login" else r["repaired_exactly"]) == r["should_fail"]
             for r in table)
    return {"rows": table, "pass": ok}


if __name__ == "__main__":
    report = evaluate()
    for row in report["rows"]:
        print(row)
    print("PASS" if report["pass"] else "FAIL")
    sys.exit(0 if report["pass"] else 1)
