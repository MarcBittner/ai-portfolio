"""Hand-written expected outcomes per month, and bad summaries the check must refuse."""

from __future__ import annotations

from . import measure, report
from .world import BY_ID

EXPECTED = {
    "clean": ([], []),
    "failover": ([], []),
    "slow-search": (["Latency: part search", "Data pipeline freshness"], []),
    "untested": ([], ["Recovery time (RTO)", "Data loss window (RPO)"]),
}

BAD_SUMMARIES = [
    ("slow-search", "All commitments were met this month with 100.0% availability."),
    ("slow-search", "Availability was 100.0%. Part search was slow."),
    ("untested", "Availability was 100.0% and recovery is on track."),
    ("failover", "Availability was 99.99% this month."),
]


def run() -> dict:
    checks = []
    for month_id, (missed, not_proven) in EXPECTED.items():
        card = measure.scorecard(BY_ID[month_id])
        checks.append({"check": f"{month_id}: misses and unproven items match the labels",
                       "passed": card["missed"] == missed and card["not_proven"] == not_proven})
    for month_id in EXPECTED:
        f = measure.facts(BY_ID[month_id])
        checks.append({"check": f"{month_id}: the code-written summary passes its own check",
                       "passed": not report.problems(report.template(f), f)})
    for month_id, text in BAD_SUMMARIES:
        found = report.problems(text, measure.facts(BY_ID[month_id]))
        checks.append({"check": f"{month_id}: refuses \"{text}\"", "passed": bool(found)})
    return {"passed": sum(c["passed"] for c in checks), "total": len(checks), "checks": checks}


if __name__ == "__main__":
    result = run()
    for c in result["checks"]:
        print("ok  " if c["passed"] else "FAIL", c["check"])
    print(f"{result['passed']}/{result['total']}")
    raise SystemExit(result["passed"] != result["total"])
