"""Eval against hand-written answer keys: `python -m relgate.evaluate`. Exit 1 below the floors."""

from __future__ import annotations

import copy
import sys

from . import agent, drill
from .data import SAMPLES
from .policies import evaluate_change

# Written from the sample definitions by hand, not generated from the checker's output.
EXPECTED = {
    "clean": set(),
    "risky": {"CC-001", "CC-002", "PG-001", "PG-002", "PG-003", "PHI-001", "PHI-002", "DR-001", "DR-002", "DR-003",
              "NET-001", "IAM-001"},
    "regression": set(),
    "injected": {"CC-003", "EKS-001", "EKS-002"},
}


def holdout() -> list[tuple[str, dict, set[str]]]:
    base = copy.deepcopy(SAMPLES["clean"])
    db = base["plan"]["resource_changes"][0]
    replaced = copy.deepcopy(base)
    replaced["plan"]["resource_changes"][0]["change"]["actions"] = ["delete", "create"]
    unmonitored = copy.deepcopy(base)
    unmonitored["plan"]["resource_changes"].pop(2)
    safe_sql = copy.deepcopy(base)
    safe_sql["migration"] = "-- DROP TABLE is only mentioned here\nALTER TABLE v ADD COLUMN a int NOT NULL DEFAULT 0;"
    https = copy.deepcopy(base)
    https["scope"].append("network")
    https["plan"]["resource_changes"].append(
        {"address": "aws_security_group.alb", "type": "aws_security_group", "change": {
            "actions": ["create"],
            "after": {"ingress": [{"from_port": 443, "to_port": 443, "cidr_blocks": ["0.0.0.0/0"]}]}}})
    costly = copy.deepcopy(base)
    costly["plan"]["resource_changes"][0]["change"]["before"] = {**db["change"]["before"],
                                                                "instance_class": "db.t4g.medium"}
    costly["plan"]["resource_changes"][0]["change"]["after"] = {**db["change"]["after"],
                                                               "instance_class": "db.r6g.2xlarge"}
    return [("database replaced", replaced, {"DATA-001"}), ("service without monitor", unmonitored, {"OBS-001"}),
            ("safe migration", safe_sql, set()), ("public HTTPS only", https, set()),
            ("large cost step", costly, {"COST-001"})]


def evaluate() -> dict:
    cases = [(k, SAMPLES[k], v) for k, v in EXPECTED.items()] + holdout()
    rules: dict[str, dict] = {}
    rows = []
    for name, change, want in cases:
        got = {f["rule"] for f in evaluate_change(change, "prod")["findings"]}
        rows.append({"case": name, "ok": got == want, "missed": sorted(want - got), "extra": sorted(got - want)})
        for rule in got | want:
            r = rules.setdefault(rule, {"tp": 0, "fp": 0, "fn": 0})
            r["tp" if rule in got & want else "fp" if rule in got else "fn"] += 1
    per_rule = {k: {"precision": v["tp"] / ((v["tp"] + v["fp"]) or 1), "recall": v["tp"] / ((v["tp"] + v["fn"]) or 1),
                    **v} for k, v in sorted(rules.items())}
    f = {"title": "t", "resources": ["a"], "verdict": "blocked", "findings": ["PHI-001 x"], "touches_phi": True,
         "cost_delta_month": 5, "finding_count": 1}
    guards = {"invented rule rejected": agent.check_summary("PHI-009 applies.", f) is not None,
              "invented number rejected": agent.check_summary("Costs 900.", f) is not None,
              "false approval rejected": agent.check_summary("It is safe to deploy.", f) is not None,
              "bad rollout rolled back": not drill.run("regression")["passed"],
              "healthy rollout kept": drill.run("healthy")["passed"]}
    return {"cases": rows, "per_rule": per_rule, "guards": guards,
            "passed": all(r["ok"] for r in rows) and all(guards.values())}


def main() -> int:
    result = evaluate()
    for r in result["cases"]:
        print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['case']}  missed={r['missed']} extra={r['extra']}")
    for name, v in result["per_rule"].items():
        print(f"  {name:9} precision {v['precision']:.2f} recall {v['recall']:.2f}")
    for name, ok in result["guards"].items():
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
