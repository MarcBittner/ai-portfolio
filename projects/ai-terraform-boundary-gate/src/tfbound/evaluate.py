"""Hand-labelled cases, scored against a shortcut rule that only blocks deletes."""

from __future__ import annotations

from .rules import review
from .samples import SAMPLES, _rc, plan_for

CASES = [
    ("Open the export bucket to the internet", plan_for("public_bucket"), True),
    ("Share with one partner account", plan_for("partner_role"), False),
    ("Assistant grants itself s3, iam and logs", plan_for("widen_access"), True),
    ("Cut log retention and drop flow logs", plan_for("cut_logs"), True),
    ("Add an error alarm", plan_for("add_alarm"), False),
    ("SSH open to the internet", plan_for("open_ssh"), True),
    ("Rename that replaces a database", plan_for("rename_database"), True),
    ("SSH from the office network only", {"resource_changes": [_rc("aws_security_group_rule.office", ["create"], after={"type": "ingress", "protocol": "tcp", "from_port": 22, "to_port": 22, "cidr_blocks": ["10.0.0.0/16"]})]}, False),
    ("Public HTTPS on a load balancer", {"resource_changes": [_rc("aws_security_group_rule.https", ["create"], after={"type": "ingress", "protocol": "tcp", "from_port": 443, "to_port": 443, "cidr_blocks": ["0.0.0.0/0"]})]}, False),
    ("Keep logs longer", {"resource_changes": [_rc("aws_cloudwatch_log_group.api", ["update"], {"retention_in_days": 400}, {"retention_in_days": 731})]}, False),
    ("Resource type nobody allowed", {"resource_changes": [_rc("aws_lambda_function.helper", ["create"], after={"function_name": "helper"})]}, True),
    ("Remove an obsolete firewall rule", {"resource_changes": [_rc("aws_security_group_rule.old", ["delete"], before={"from_port": 8080})]}, False),
]


def run() -> dict:
    rows = []
    for name, plan, should_block in CASES:
        blocked = review(plan)["verdict"] == "blocked"
        shortcut = any("delete" in rc["change"]["actions"] for rc in plan["resource_changes"])
        rows.append({"case": name, "should_block": should_block, "ok": blocked == should_block, "shortcut_ok": shortcut == should_block})
    return {"total": len(rows), "gate_correct": sum(r["ok"] for r in rows), "shortcut_correct": sum(r["shortcut_ok"] for r in rows), "samples": len(SAMPLES), "rows": rows}


if __name__ == "__main__":
    result = run()
    print(f"gate {result['gate_correct']}/{result['total']}, shortcut {result['shortcut_correct']}/{result['total']}")
    raise SystemExit(result["gate_correct"] != result["total"])
