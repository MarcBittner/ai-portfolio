"""Rough monthly AWS cost per resource. The prices are made-up round numbers, not a quote."""

from __future__ import annotations

HOURS = 730
INSTANCE_HOURLY = {
    "t3.small": 0.021, "t3.medium": 0.042, "t3.large": 0.083, "m6i.large": 0.096, "m6i.xlarge": 0.192, "g5.xlarge": 1.0,
    "db.t3.medium": 0.068, "db.r6g.large": 0.215, "db.r6g.xlarge": 0.43,
}
NAT_HOURLY = 0.045
ALB_HOURLY = 0.023
VCPU_HOURLY = 0.04
GB_HOURLY = 0.0045
LOG_GB_MONTH = 0.03
LOG_GB_INGEST_PER_MONTH = 20


def _num(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def monthly(rtype: str, attrs: dict | None, plan_attrs: dict[str, dict]) -> float:
    if not attrs:
        return 0.0
    if rtype == "aws_db_instance":
        base = INSTANCE_HOURLY.get(str(attrs.get("instance_class")), 0.1) * HOURS
        return base * (2 if attrs.get("multi_az") else 1)
    if rtype == "aws_eks_node_group":
        types = attrs.get("instance_types") or ["t3.medium"]
        scaling = (attrs.get("scaling_config") or [{}])[0]
        return INSTANCE_HOURLY.get(str(types[0]), 0.1) * HOURS * _num(scaling.get("desired_size"))
    if rtype == "aws_nat_gateway":
        return NAT_HOURLY * HOURS
    if rtype == "aws_lb":
        return ALB_HOURLY * HOURS
    if rtype == "aws_ecs_service":
        task = plan_attrs.get(str(attrs.get("task_definition")), {})
        cpu = _num(task.get("cpu") or 512) / 1024
        mem = _num(task.get("memory") or 1024) / 1024
        return (cpu * VCPU_HOURLY + mem * GB_HOURLY) * HOURS * _num(attrs.get("desired_count"))
    if rtype == "aws_cloudwatch_log_group":
        days = _num(attrs.get("retention_in_days"))
        months_kept = days / 30 if days else 24
        return LOG_GB_INGEST_PER_MONTH * months_kept * LOG_GB_MONTH
    return 0.0
