"""Checks a `terraform show -json` plan and the open vulnerability findings for one service."""

import json
import re
import sys
from datetime import date

from .controls import label

DEADLINE_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}
SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY", re.IGNORECASE)
CHECKED = ("access", "network", "encryption", "logging", "backup", "vulnerability")


def _finding(control: str, where: str, problem: str, fix: str) -> dict:
    return {"control": label(control), "where": where, "problem": problem, "fix": fix}


def _as_list(value):
    return value if isinstance(value, list) else [value]


def _iam(where: str, document: str) -> list[dict]:
    out = []
    for st in _as_list(json.loads(document).get("Statement", [])):
        actions = _as_list(st.get("Action", []))
        broad = [a for a in actions if a == "*" or a.endswith(":*")]
        if st.get("Effect") == "Allow" and broad and "*" in _as_list(st.get("Resource", [])):
            out.append(
                _finding(
                    "access",
                    where,
                    f"Allows {', '.join(broad)} on every resource",
                    "List the exact actions and resource ARNs",
                )
            )
    return out


def check_resource(rtype: str, address: str, after: dict) -> list[dict]:
    out = []
    if rtype == "aws_db_instance":
        if not after.get("storage_encrypted"):
            out.append(
                _finding(
                    "encryption",
                    address,
                    "Database storage is not encrypted",
                    "storage_encrypted = true",
                )
            )
        if after.get("publicly_accessible"):
            out.append(
                _finding(
                    "network",
                    address,
                    "Database is reachable from the internet",
                    "publicly_accessible = false",
                )
            )
        if after.get("backup_retention_period", 0) < 7:
            out.append(
                _finding(
                    "backup",
                    address,
                    "Backups are kept for under 7 days",
                    "backup_retention_period = 35",
                )
            )
    elif rtype == "aws_s3_bucket_public_access_block":
        flags = (
            "block_public_acls",
            "block_public_policy",
            "ignore_public_acls",
            "restrict_public_buckets",
        )
        if not all(after.get(f) for f in flags):
            out.append(
                _finding(
                    "network",
                    address,
                    "Storage bucket can be made public",
                    "Set all four public access blocks to true",
                )
            )
    elif rtype == "aws_vpc_security_group_ingress_rule":
        if after.get("cidr_ipv4") == "0.0.0.0/0" and after.get("from_port") != 443:
            out.append(
                _finding(
                    "network",
                    address,
                    f"Port {after.get('from_port')} is open to the whole internet",
                    "Allow only the load balancer security group",
                )
            )
    elif rtype in ("aws_iam_policy", "aws_iam_role_policy"):
        out += _iam(address, after.get("policy") or "{}")
    elif rtype == "aws_ecs_task_definition":
        for box in json.loads(after.get("container_definitions") or "[]"):
            for env in box.get("environment", []):
                if SECRET_NAME.search(env.get("name", "")) and env.get("value"):
                    out.append(
                        _finding(
                            "access",
                            address,
                            f"{env['name']} is written in plain text",
                            "Read it from AWS Secrets Manager (secrets / valueFrom)",
                        )
                    )
    # retention 0 means "never expire"
    elif rtype == "aws_cloudwatch_log_group" and 0 < (after.get("retention_in_days") or 0) < 365:
        out.append(
            _finding("logging", address, "Logs are deleted within a year", "retention_in_days = 400")
        )
    return out


def check_plan(plan: dict) -> list[dict]:
    out = []
    for rc in plan.get("resource_changes", []):
        after = rc.get("change", {}).get("after")
        if after is not None:
            out += check_resource(rc["type"], rc["address"], after)
    return out


def due_in(vuln: dict, today: date) -> int:
    age = (today - date.fromisoformat(vuln["first_seen"])).days
    return DEADLINE_DAYS[vuln["severity"]] - age


def blocks_release(vuln: dict, today: date) -> bool:
    if vuln["status"] == "patched":
        return False
    accepted = vuln.get("accepted_until")
    if accepted and date.fromisoformat(accepted) >= today:
        return False
    return vuln["severity"] == "critical" or due_in(vuln, today) < 0


def check_vulns(vulns: list[dict], today: date) -> list[dict]:
    out = []
    for v in vulns:
        if blocks_release(v, today):
            left = due_in(v, today)
            when = f"{-left} days overdue" if left < 0 else f"due in {left} days"
            out.append(
                _finding(
                    "vulnerability",
                    f"{v['package']} {v['id']}",
                    f"Open {v['severity']} vulnerability, {when}",
                    f"Upgrade to {v['fixed_in']}",
                )
            )
    return out


def evaluate(plan: dict, vulns: list[dict], today: date) -> dict:
    findings = check_plan(plan) + check_vulns(vulns, today)
    failed = {f["control"]["key"] for f in findings}
    return {
        "passed": not findings,
        "findings": findings,
        "controls": {key: key not in failed for key in CHECKED},
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: python -m release_evidence.gate plan.json [vulns.json]")
        return 2
    with open(args[0]) as f:
        plan = json.load(f)
    vulns = []
    if len(args) > 1:
        with open(args[1]) as f:
            vulns = json.load(f)
    result = evaluate(plan, vulns, date.today())
    for item in result["findings"]:
        c = item["control"]
        print(f"BLOCK {item['where']}: {item['problem']} [SOC 2 {c['soc2']}, HIPAA {c['hipaa']}]")
    print("gate passed" if result["passed"] else "gate failed")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
