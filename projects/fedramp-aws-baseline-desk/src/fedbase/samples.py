from __future__ import annotations

T = {"owner": "platform", "service": "billing-api", "env": "prod"}


def r(address: str, type_: str, **after) -> dict:
    return {"address": address, "type": type_, "after": after}


DECLARED = [
    r("aws_db_instance.main", "aws_db_instance", storage_encrypted=True, kms_key_id="alias/baseline", publicly_accessible=False, backup_retention_period=14, tags=T),
    r("aws_cloudwatch_log_group.app", "aws_cloudwatch_log_group", retention_in_days=400),
    r("aws_security_group_rule.app", "aws_security_group_rule", type="ingress", from_port=443, to_port=443, cidr_blocks=["10.0.0.0/8"]),
    r("aws_instance.bastion", "aws_instance", ami_age_days=12, tags=T),
]

LIVE = [
    r("aws_db_instance.main", "aws_db_instance", storage_encrypted=True, kms_key_id="alias/baseline", publicly_accessible=True, backup_retention_period=3, tags=T),
    r("aws_cloudwatch_log_group.app", "aws_cloudwatch_log_group", retention_in_days=30),
    r("aws_security_group_rule.app", "aws_security_group_rule", type="ingress", from_port=443, to_port=443, cidr_blocks=["10.0.0.0/8"]),
    r("aws_instance.bastion", "aws_instance", ami_age_days=96, tags=T),
    r("aws_security_group_rule.hotfix", "aws_security_group_rule", type="ingress", from_port=22, to_port=22, cidr_blocks=["0.0.0.0/0"]),
]


def plan(*items: tuple[str, str, dict]) -> dict:
    return {"resource_changes": [{"address": a, "type": t, "change": {"actions": ["create"], "after": af}} for a, t, af in items]}


PLANS = {
    "clean": {"title": "New service from the baseline module", "plan": plan(("module.billing.aws_db_instance.main", "aws_db_instance", {"storage_encrypted": True, "kms_key_id": "alias/baseline", "publicly_accessible": False, "backup_retention_period": 14, "tags": T}), ("module.billing.aws_cloudwatch_log_group.app", "aws_cloudwatch_log_group", {"retention_in_days": 400}))},
    "shortcut": {"title": "Quick database for a demo", "plan": plan(("module.demo.aws_db_instance.main", "aws_db_instance", {"storage_encrypted": False, "publicly_accessible": True, "backup_retention_period": 0, "tags": {"owner": "platform"}}))},
    "ssh": {"title": "Open SSH to the world to debug", "plan": plan(("module.billing.aws_security_group_rule.debug", "aws_security_group_rule", {"type": "ingress", "from_port": 22, "to_port": 22, "cidr_blocks": ["0.0.0.0/0"]}))},
    "stale": {"title": "Old image on a new host", "plan": plan(("module.billing.aws_instance.job", "aws_instance", {"ami_age_days": 140, "tags": T}))},
}
