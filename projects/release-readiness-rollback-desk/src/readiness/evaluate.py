"""Labelled checks, scored per class. Telemetry is synthetic; rollback plans are hand-written."""

from __future__ import annotations

from .burn import evaluate, series
from .gate import review_plan

SEEDS = range(20)
EXPECT_TRIP = {"none": None, "blip": None, "errors": "availability", "latency": "latency", "quality": "task_success"}

# (plan, elements a reader would say are present)
PLANS = [
    ("Revert to the previous image. Trigger: any burn-rate alert. The on-call SRE decides. No schema migration.", "target trigger decider data"),
    ("Run helm rollback to the last release when the error rate exceeds 1%. The release owner calls it. The database change is backward compatible.",
     "target trigger decider data"),
    ("We abort the rollout if the latency alert fires. Decision by the incident commander.", "target trigger decider"),
    ("Revert the commit. Stored data is untouched.", "target data"),
    ("If something looks wrong we will roll back quickly.", ""),
    ("The team is confident and has tested this carefully.", ""),
    ("Rollout undo brings back the last known good version. The tech lead approves it.", "target decider"),
    ("Pin sha256:77aa01 again. The backfill can be re-run safely.", "target data"),
    ("Priya from the platform group makes the call if customers complain. We redeploy yesterday's build.", "target trigger decider"),
    ("Threshold: task success under 95%. We then go back to the old model.", "target trigger"),
]


def run() -> dict:
    gate = []
    for fault, want in EXPECT_TRIP.items():
        got = [evaluate(series(fault, s))["trip"] for s in SEEDS]
        gate.append({"class": fault, "right": sum((t["slo"] if t else None) == want for t in got), "of": len(got)})
    plans = []
    for key in ("target", "trigger", "decider", "data"):
        right = sum(bool(review_plan(text)[key]) == (key in want.split()) for text, want in PLANS)
        false_pass = sum(bool(review_plan(text)[key]) and key not in want.split() for text, want in PLANS)
        plans.append({"class": key, "right": right, "of": len(PLANS), "false_pass": false_pass})
    passed = all(r["right"] == r["of"] for r in gate) and all(r["false_pass"] == 0 for r in plans)
    return {"canary_gate": gate, "plan_rules": plans, "passed": passed,
            "gates": "canary: every case in every class; plan rules: no element passed that is not there (misses are shown, they only cost a rewrite)"}


if __name__ == "__main__":
    result = run()
    for section in ("canary_gate", "plan_rules"):
        print(section)
        for row in result[section]:
            print(f"  {row['class']:10} {row['right']}/{row['of']}")
    print("PASS" if result["passed"] else "FAIL")
    raise SystemExit(0 if result["passed"] else 1)
