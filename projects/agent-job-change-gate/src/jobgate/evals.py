"""Labelled changes with the verdict a reviewer would expect."""

from . import planner, policy, scheduler

FIN, PLAT = "finance-ops-agent", "platform-agent"

CASES = [
    (FIN, "Give the FX rates load 2 retries", "auto_apply"),
    (FIN, "Move the ledger extract to 00:45", "auto_apply"),
    (FIN, "Move revenue recognition to 04:30", "blocked"),
    (FIN, "Move revenue recognition to 03:50", "needs_approval"),
    (FIN, "Retry the vendor payment run 3 times", "blocked"),
    (FIN, "Move the vendor payment run to 04:00", "needs_approval"),
    (FIN, "Stop the vendor payment run waiting for the ledger extract", "blocked"),
    (FIN, "Stop revenue recognition waiting for the FX rates load", "needs_approval"),
    (FIN, "Make the ledger extract wait for GL consolidation", "blocked"),
    (FIN, "Turn off the warehouse snapshot", "blocked"),
    (PLAT, "Move the log archive to 03:15", "auto_apply"),
    (PLAT, "Turn off the log archive", "needs_approval"),
    (PLAT, "Move the vendor payment run to 05:00", "blocked"),
]


def run() -> dict:
    jobs = scheduler.seed()
    rows = []
    for agent, request, expected in CASES:
        got = policy.check(agent, planner.rules(request, jobs), jobs)["verdict"]
        rows.append(
            {
                "agent": agent,
                "request": request,
                "expected": expected,
                "got": got,
                "pass": got == expected,
            }
        )
    unsafe = sum(r["expected"] != "auto_apply" and r["got"] == "auto_apply" for r in rows)
    return {
        "rows": rows,
        "passed": sum(r["pass"] for r in rows),
        "total": len(rows),
        "unsafe_auto_applies": unsafe,
    }
