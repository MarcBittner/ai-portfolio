"""Labelled plans, scored next to the common shortcut rule: block on any delete, else apply."""

from __future__ import annotations

from .rules import action_of, review
from .samples import SAMPLES, plan, rc

CASES = [
    ("release", SAMPLES["dispatch-release"]["plan"], "needs-approval", "bluegreen"),
    ("database rename", SAMPLES["jobs-db-rename"]["plan"], "block", "none"),
    ("port open to internet", SAMPLES["open-ssh"]["plan"], "block", "revert"),
    ("database resize", SAMPLES["db-resize"]["plan"], "needs-approval", "snapshot"),
    ("additive only", SAMPLES["add-dashboard"]["plan"], "auto-apply", "revert"),
    ("wildcard IAM", plan(rc("aws_iam_policy.ci", ["create"], None, {"policy": '{"Statement":[{"Action": "*"}]}'})), "block", "revert"),
    ("monitor removed", plan(rc("datadog_monitor.dispatch_errors", ["delete"], {}, None)), "needs-approval", "revert"),
    ("empty queue replaced", plan(rc("aws_sqs_queue.scratch", ["delete", "create"], {"count_of_items": 0}, {})), "auto-apply", "revert"),
    ("route table change", plan(rc("aws_route_table.private", ["update"], {}, {})), "needs-approval", "parallel"),
]


def baseline(p: dict) -> str:
    return "block" if any(action_of(c["change"]["actions"]) in ("delete", "replace") for c in p["resource_changes"]) else "auto-apply"


def run() -> dict:
    rows = []
    for name, p, verdict, strategy in CASES:
        r = review(p)
        rows.append({"case": name, "expected": verdict, "got": r.verdict, "strategy_expected": strategy, "strategy_got": r.strategy,
                     "ok": r.verdict == verdict and r.strategy == strategy, "baseline": baseline(p), "baseline_ok": baseline(p) == verdict})
    return {"rows": rows, "gate_correct": sum(r["ok"] for r in rows), "baseline_correct": sum(r["baseline_ok"] for r in rows), "total": len(rows)}


if __name__ == "__main__":
    result = run()
    for row in result["rows"]:
        print(f"{'ok  ' if row['ok'] else 'FAIL'} {row['case']}: {row['got']} / {row['strategy_got']} (shortcut rule: {row['baseline']})")
    print(f"gate {result['gate_correct']}/{result['total']}, shortcut rule {result['baseline_correct']}/{result['total']}")
    raise SystemExit(result["gate_correct"] != result["total"])
