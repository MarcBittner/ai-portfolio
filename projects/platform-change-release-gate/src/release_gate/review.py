from __future__ import annotations

import json
from typing import Any

SEVERITY = {"block": 3, "warn": 2, "info": 1}


def _after(rc: dict[str, Any]) -> dict[str, Any]:
    return (rc.get("change") or {}).get("after") or {}


def _before(rc: dict[str, Any]) -> dict[str, Any]:
    return (rc.get("change") or {}).get("before") or {}


def _actions(rc: dict[str, Any]) -> list[str]:
    return list((rc.get("change") or {}).get("actions") or [])


def _wildcard(policy: Any) -> bool:
    if isinstance(policy, str):
        try:
            policy = json.loads(policy)
        except ValueError:
            return False
    stmts = (policy or {}).get("Statement", []) if isinstance(policy, dict) else []
    if isinstance(stmts, dict):
        stmts = [stmts]
    for s in stmts:
        acts = s.get("Action", [])
        acts = [acts] if isinstance(acts, str) else acts
        if s.get("Effect") == "Allow" and any(a == "*" or a.endswith(":*") for a in acts):
            return True
    return False


def _rule_open_ingress(rc):
    a = _after(rc)
    open_world = "0.0.0.0/0" in (a.get("cidr_blocks") or [])
    if rc.get("type") == "aws_security_group_rule" and a.get("type") == "ingress" and open_world:
        port = a.get("from_port")
        sev = "block" if port in (22, 3306, 5432, 6379, 3389) else "warn"
        return sev, f"Ingress open to the internet on port {port}", "Restrict cidr_blocks to the VPC or a bastion"
    return None


def _rule_destroy_stateful(rc):
    if rc.get("type") in {"aws_db_instance", "aws_rds_cluster", "aws_ebs_volume", "aws_efs_file_system"}:
        acts = _actions(rc)
        if "delete" in acts:
            how = "replaced" if "create" in acts else "destroyed"
            return "block", f"Stateful resource would be {how}: data is lost unless a snapshot is restored", "Take a snapshot, use create_before_destroy or prevent_destroy, and plan a migration window"
    return None


def _rule_unencrypted(rc):
    a = _after(rc)
    if rc.get("type") in {"aws_db_instance", "aws_ebs_volume"} and a.get("storage_encrypted", a.get("encrypted")) is False:
        return "warn", "Storage is not encrypted at rest", "Set storage_encrypted = true (forces a replacement on existing RDS, schedule it)"
    return None


def _rule_single_az(rc):
    a = _after(rc)
    if rc.get("type") == "aws_db_instance" and a.get("multi_az") is False:
        return "warn", "Database is single-AZ: an AZ failure is an outage", "Enable multi_az before the next release window"
    return None


def _rule_wildcard_iam(rc):
    a = _after(rc)
    if rc.get("type") in {"aws_iam_role_policy", "aws_iam_policy"} and _wildcard(a.get("policy")):
        who = a.get("role", "a role")
        return "block", f"IAM policy grants Action * on {who}: an AI or CI agent holding it can do anything", "Scope the policy to the actions the agent's tools need and require approval for production writes"
    return None


def _rule_node_upgrade(rc):
    b, a = _before(rc), _after(rc)
    if rc.get("type") == "aws_eks_node_group" and b.get("version") and a.get("version") != b.get("version"):
        return "info", f"Node group version {b['version']} -> {a['version']}: rolling replacement of every node", "Roll through a canary node group, check PodDisruptionBudgets first"
    return None


RULES = [_rule_open_ingress, _rule_destroy_stateful, _rule_unencrypted, _rule_single_az, _rule_wildcard_iam, _rule_node_upgrade]


def review_plan(plan: dict[str, Any]) -> dict[str, Any]:
    changes = plan.get("resource_changes")
    if not isinstance(changes, list):
        raise ValueError("plan needs a resource_changes list (terraform show -json)")
    findings = []
    for rc in changes:
        for rule in RULES:
            hit = rule(rc)
            if hit:
                sev, why, fix = hit
                findings.append({"address": rc.get("address", "?"), "severity": sev, "why": why, "fix": fix, "actions": _actions(rc)})
    findings.sort(key=lambda f: -SEVERITY[f["severity"]])
    blocked = any(f["severity"] == "block" for f in findings)
    return {"resources": len(changes), "findings": findings, "verdict": "blocked" if blocked else ("review" if findings else "clear")}


def seed_plan() -> dict[str, Any]:
    pol = json.dumps({"Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]})
    return {"resource_changes": [
        {"address": "aws_security_group_rule.db_ingress", "type": "aws_security_group_rule", "change": {"actions": ["create"], "after": {"type": "ingress", "from_port": 3306, "to_port": 3306, "cidr_blocks": ["0.0.0.0/0"]}}},
        {"address": "aws_db_instance.orders", "type": "aws_db_instance", "change": {"actions": ["delete", "create"], "before": {"storage_encrypted": True}, "after": {"engine": "mysql", "storage_encrypted": False, "multi_az": False}}},
        {"address": "aws_eks_node_group.workers", "type": "aws_eks_node_group", "change": {"actions": ["update"], "before": {"version": "1.29"}, "after": {"version": "1.30"}}},
        {"address": "aws_iam_role_policy.review_agent", "type": "aws_iam_role_policy", "change": {"actions": ["create"], "after": {"role": "review-agent", "policy": pol}}},
        {"address": "aws_s3_bucket.logs", "type": "aws_s3_bucket", "change": {"actions": ["no-op"], "after": {}}},
    ]}
