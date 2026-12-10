"""Scores a `terraform show -json` plan and picks how each resource gets undone."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

STATEFUL = {"aws_db_instance", "aws_rds_cluster", "aws_dynamodb_table", "aws_s3_bucket", "aws_efs_file_system", "aws_sqs_queue"}

STRATEGIES = {
    "revert": ("Revert and re-apply", "Revert the commit and apply again. Nothing is lost."),
    "bluegreen": ("Blue/green with automatic rollback", "Send 10% of traffic to the new tasks; if the monitor alarms, CodeDeploy moves traffic back."),
    "alias": ("Weighted Lambda alias", "Give the new version 10% on the alias; if the monitor alarms, set its weight to 0."),
    "snapshot": ("Snapshot, then change in a window", "Take a snapshot first, apply off peak, restore the previous setting if latency rises."),
    "parallel": ("Build alongside, then swap", "Create the new object next to the old one, move traffic, keep the old one for a day."),
    "none": ("No rollback exists", "Applying this destroys data. Split it: create the new store, copy, switch reads, remove the old one later."),
}
ORDER = ["revert", "alias", "bluegreen", "parallel", "snapshot", "none"]


@dataclass
class Finding:
    address: str
    action: str
    points: int
    reason: str
    strategy: str


@dataclass
class Review:
    score: int
    verdict: str
    strategy: str
    findings: list[Finding] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["strategy_name"], d["strategy_how"] = STRATEGIES[self.strategy]
        return d


class BadPlan(ValueError):
    pass


def action_of(actions: list[str]) -> str:
    if "delete" in actions and "create" in actions:
        return "replace"
    return actions[0] if actions else "no-op"


def _open_to_world(after: dict) -> list[int]:
    ports = []
    for rule in after.get("ingress") or []:
        if "0.0.0.0/0" in (rule.get("cidr_blocks") or []) and rule.get("from_port") != 443:
            ports.append(rule.get("from_port"))
    return ports


def score_resource(address: str, rtype: str, action: str, before: dict, after: dict) -> Finding:
    def f(points: int, reason: str, strategy: str) -> Finding:
        return Finding(address, action, points, reason, strategy)

    if rtype in STATEFUL:
        if action in ("delete", "replace"):
            if after.get("count_of_items") == 0 or before.get("count_of_items") == 0:
                return f(15, "Replaces a data store that holds nothing yet.", "revert")
            return f(90, "Destroys a data store. A revert brings back an empty one.", "none")
        if action == "update":
            if before.get("deletion_protection") and not after.get("deletion_protection"):
                return f(55, "Turns off deletion protection on a data store.", "snapshot")
            if before.get("instance_class") != after.get("instance_class"):
                return f(40, f"Resizes the database ({before.get('instance_class')} to {after.get('instance_class')}); expect a failover.", "snapshot")
            return f(10, "Changes settings on a data store without replacing it.", "revert")
    if rtype in ("aws_ecs_service", "aws_ecs_task_definition"):
        if action == "update" and (after.get("desired_count") or 0) < (before.get("desired_count") or 0):
            return f(40, f"Cuts running tasks from {before.get('desired_count')} to {after.get('desired_count')}.", "bluegreen")
        if action != "create":
            return f(30, "Ships new code to a service that is taking live requests.", "bluegreen")
    if rtype == "aws_lambda_function" and action != "create":
        return f(20, "Changes a function on the live path.", "alias")
    if rtype in ("aws_security_group", "aws_security_group_rule") and action != "delete":
        ports = _open_to_world(after)
        if ports:
            return f(70, f"Opens port {', '.join(map(str, ports))} to the whole internet.", "revert")
    if rtype in ("aws_iam_policy", "aws_iam_role_policy") and action != "delete":
        if '"Action":"*"' in str(after.get("policy", "")).replace(" ", ""):
            return f(70, "Grants every action (Action: *).", "revert")
        return f(20, "Changes who is allowed to do what.", "revert")
    if rtype in ("aws_route_table", "aws_route", "aws_vpc", "aws_subnet", "aws_lb", "aws_lb_target_group") and action != "create":
        return f(45, "Changes the network path that requests travel.", "parallel")
    if rtype == "datadog_monitor" and action in ("delete", "replace"):
        return f(45, "Removes a monitor, so an automatic rollback would have no signal.", "revert")
    if action in ("delete", "replace"):
        return f(25, "Removes or replaces a stateless resource.", "parallel")
    return f(3, "Adds or adjusts a resource with no live traffic or data at stake.", "revert")


def review(plan: dict) -> Review:
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list):
        raise BadPlan("expected the JSON from `terraform show -json plan.out`, with a resource_changes list")
    findings = []
    for rc in changes:
        try:
            change = rc["change"]
            action = action_of(change["actions"])
            if action in ("no-op", "read"):
                continue
            findings.append(score_resource(rc["address"], rc["type"], action, change.get("before") or {}, change.get("after") or {}))
        except (KeyError, TypeError, AttributeError) as exc:
            raise BadPlan(f"malformed resource change: {exc}") from exc
    findings.sort(key=lambda x: -x.points)
    if not findings:
        return Review(0, "auto-apply", "revert")
    score = min(100, findings[0].points + sum(x.points for x in findings[1:]) // 4)
    strategy = max((x.strategy for x in findings), key=ORDER.index)
    if strategy == "none" or any(x.points >= 70 for x in findings):
        verdict = "block"
    elif score >= 25:
        verdict = "needs-approval"
    else:
        verdict = "auto-apply"
    pre = []
    used = {x.strategy for x in findings}
    if "snapshot" in used:
        pre.append("A snapshot taken in the last hour")
    if used & {"bluegreen", "alias"}:
        pre.append("A Datadog monitor on error rate wired to the rollback")
    if "parallel" in used:
        pre.append("The old resource kept until traffic is confirmed")
    if verdict == "needs-approval":
        pre.append("A second engineer has read the plan")
    return Review(score, verdict, strategy, findings, pre)
