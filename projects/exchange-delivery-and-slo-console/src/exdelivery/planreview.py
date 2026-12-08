"""Terraform plan review: deterministic rules over a small plan summary."""

from __future__ import annotations

STATEFUL = ("aws_msk_cluster", "aws_db_instance", "aws_rds_cluster", "aws_elasticache_replication_group", "aws_dynamodb_table")

PLANS: dict[str, dict] = {
    "scale-edge-nodes": {"title": "Add ws-edge node capacity ahead of an event", "changes": [
        {"addr": "aws_eks_node_group.ws_edge", "action": "update", "attrs": {"scaling_config.max_size": [12, 20], "scaling_config.desired_size": [8, 12]}},
        {"addr": "aws_cloudwatch_metric_alarm.ws_conn_high", "action": "create", "attrs": {}},
    ]},
    "tidy-networking": {"title": "Networking cleanup and cluster rebuild", "changes": [
        {"addr": "aws_msk_cluster.orders", "action": "replace", "attrs": {"kafka_version": ["3.5.1", "3.6.0"]}},
        {"addr": "aws_security_group_rule.edge_ingress", "action": "update", "attrs": {"cidr_blocks": [["10.0.0.0/16"], ["0.0.0.0/0"]], "from_port": [8443, 8443]}},
        {"addr": "aws_iam_policy.ci_deploy", "action": "update", "attrs": {"policy.Action": [["eks:Describe*"], ["*"]]}},
        {"addr": "aws_db_instance.ledger", "action": "update", "attrs": {"deletion_protection": [True, False]}},
    ]},
}


def review(plan_id: str) -> dict:
    plan = PLANS[plan_id]
    findings = []
    for ch in plan["changes"]:
        rtype = ch["addr"].split(".")[0]
        if ch["action"] in ("replace", "delete") and rtype in STATEFUL:
            findings.append({"severity": "block", "addr": ch["addr"], "rule": "stateful-destroy", "text": f"{ch['action']} of a stateful resource ({rtype}) would drop data or live connections"})
        for attr, (old, new) in ch["attrs"].items():
            if attr == "cidr_blocks" and "0.0.0.0/0" in new:
                findings.append({"severity": "block", "addr": ch["addr"], "rule": "open-ingress", "text": f"ingress opened from {old[0]} to 0.0.0.0/0"})
            if attr.endswith("Action") and "*" in new:
                findings.append({"severity": "block", "addr": ch["addr"], "rule": "iam-wildcard", "text": "IAM action widened to *: not least privilege"})
            if attr == "deletion_protection" and new is False:
                findings.append({"severity": "warn", "addr": ch["addr"], "rule": "protection-off", "text": "deletion protection turned off on a stateful database"})
            if attr.endswith("max_size") and new > old * 2:
                findings.append({"severity": "warn", "addr": ch["addr"], "rule": "cost-jump", "text": f"max size more than doubles ({old} to {new})"})
    verdict = "block" if any(f["severity"] == "block" for f in findings) else ("needs_review" if findings else "pass")
    counts = {a: sum(1 for c in plan["changes"] if c["action"] == a) for a in ("create", "update", "replace", "delete")}
    return {"plan": plan_id, "title": plan["title"], "changes": plan["changes"], "counts": counts, "findings": findings, "verdict": verdict}
