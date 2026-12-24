"""Policy checks over `terraform show -json` plan output. The page, the CLI and the Jenkins stage all call review()."""

import ipaddress
import json
import sys

LOW_SIDE = ipaddress.ip_network("10.10.0.0/16")
MIN_BACKUP_DAYS = 7


class BadPlan(ValueError):
    pass


def resources(plan: dict) -> list[dict]:
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list):
        raise BadPlan("this is not `terraform show -json` output: it has no resource_changes list")
    out = []
    for item in changes:
        change = item.get("change") if isinstance(item, dict) else None
        if not isinstance(change, dict) or not isinstance(item.get("address"), str) or not isinstance(item.get("type"), str):
            raise BadPlan("a resource_changes entry lacks address, type or change")
        after = change.get("after")
        if isinstance(after, dict):
            out.append({"address": item["address"], "type": item["type"], "actions": change.get("actions") or [], "after": after})
    return out


def _json(value) -> object:
    try:
        return json.loads(value) if isinstance(value, str) else None
    except (json.JSONDecodeError, RecursionError):
        return None


def _list(value) -> list:
    return value if isinstance(value, list) else [] if value is None else [value]


def _from_low(cidr) -> bool:
    try:
        net = ipaddress.ip_network(cidr, strict=False)
    except (ValueError, TypeError):
        return False
    return net.version == 4 and net.overlaps(LOW_SIDE)


def boundary(r: dict) -> str | None:
    a = r["after"]
    if r["type"] in ("aws_vpc_peering_connection", "aws_ec2_transit_gateway_vpc_attachment"):
        return "joins two networks directly, so traffic can pass without going through the guard"
    if r["type"] == "aws_security_group_rule" and a.get("type") == "ingress":
        cidrs = a.get("cidr_blocks")
    elif r["type"] == "aws_vpc_security_group_ingress_rule":
        cidrs = a.get("cidr_ipv4")
    else:
        return None
    hits = [c for c in _list(cidrs) if _from_low(c)]
    return f"lets the low side network {', '.join(hits)} open port {a.get('from_port')} on another side" if hits else None


def access(r: dict) -> str | None:
    if r["type"] not in ("aws_iam_role_policy", "aws_iam_policy"):
        return None
    doc = _json(r["after"].get("policy"))
    for statement in _list(doc.get("Statement")) if isinstance(doc, dict) else []:
        if not isinstance(statement, dict) or statement.get("Effect") != "Allow":
            continue
        wide = [x for x in _list(statement.get("Action")) if isinstance(x, str) and "*" in x]
        if wide:
            return f"allows {', '.join(wide)} on {', '.join(map(str, _list(statement.get('Resource'))))}"
    return None


def images(r: dict) -> str | None:
    if r["type"] != "aws_ecs_task_definition":
        return None
    containers = _json(r["after"].get("container_definitions"))
    loose = [str(c.get("image")) for c in _list(containers) if isinstance(c, dict) and "@sha256:" not in str(c.get("image"))]
    return f"runs {', '.join(loose)}, which can change without any change to this code" if loose else None


def copies(r: dict) -> str | None:
    a = r["after"]
    if r["type"] == "aws_ecs_service":
        n = a.get("desired_count")
        return f"runs {n} copy, so one failed task or zone stops it" if isinstance(n, int) and n < 2 else None
    if r["type"] == "aws_appautoscaling_target":
        n = a.get("min_capacity")
        return f"lets scaling shrink the service to {n} copy" if isinstance(n, int) and n < 2 else None
    return None


def standby(r: dict) -> str | None:
    if r["type"] == "aws_db_instance" and not r["after"].get("multi_az"):
        return "has no standby in a second zone"
    return None


def backups(r: dict) -> str | None:
    if r["type"] != "aws_db_instance":
        return None
    days = r["after"].get("backup_retention_period")
    days = days if isinstance(days, int) else 0
    return f"keeps {days} day(s) of restore points, under the {MIN_BACKUP_DAYS} required" if days < MIN_BACKUP_DAYS else None


def encryption(r: dict) -> str | None:
    a = r["type"], r["after"]
    if a[0] == "aws_db_instance" and (not a[1].get("storage_encrypted") or a[1].get("publicly_accessible")):
        return "is unencrypted or reachable from the internet"
    if a[0] == "aws_sqs_queue" and not (a[1].get("sqs_managed_sse_enabled") or a[1].get("kms_master_key_id")):
        return "is not encrypted at rest"
    return None


def destroys(r: dict) -> str | None:
    if "delete" in r["actions"] and r["type"] in ("aws_db_instance", "aws_sqs_queue", "aws_s3_bucket", "aws_efs_file_system"):
        return "would be deleted, and its data with it"
    return None


RULES = [
    ("boundary", "Only the guard connects the two sides", boundary,
     "The whole point of a cross-domain platform is that data moves one way, through checks. A network route around the guard is a second door that nobody inspects.",
     "Send the report data through the transfer queue like any other file, and let the guard release it."),
    ("access", "Task roles name exact actions", access,
     "If the guard is compromised, a wildcard role hands the attacker everything it covers, including data on the other side.",
     "Read the denied call in CloudTrail and add that one action on that one resource."),
    ("images", "Containers are pinned by digest", images,
     "A tag like latest can point at different code tomorrow. An accreditor will ask which build was running, and a tag cannot answer.",
     "Have the pipeline push the image, read its digest and write `name@sha256:...` into the variables file."),
    ("copies", "Each service keeps two copies", copies,
     "With one copy, files stop moving while a replacement starts. The saving is one small task; the cost is a missed transfer.",
     "Keep two copies here and save money on non-production by scaling it to zero overnight instead."),
    ("standby", "The audit database has a standby", standby,
     "The audit trail is the evidence of what crossed. Without a standby, a zone failure means restoring from backup while transfers wait.",
     "Keep multi_az on. Look at the instance size first if the bill is the worry."),
    ("backups", "Restore points cover a week", backups,
     "Bad data is often noticed days later. One day of backups can be gone before anyone asks.",
     f"Set backup_days to at least {MIN_BACKUP_DAYS}, and rehearse a restore so the number means something."),
    ("encryption", "Stores are encrypted and private", encryption,
     "Data at rest on either side is still sensitive data.",
     "Turn on encryption and keep the database off the internet."),
    ("destroys", "No data store is deleted or replaced", destroys,
     "Terraform replaces some resources when a name or setting changes. The plan says so, and it is easy to scroll past.",
     "Use a `moved` block or keep the old identifier, and take a snapshot before any replacement."),
]


def review(plan: dict) -> dict:
    found = resources(plan)
    findings, passed = [], []
    for rule, title, check, why, fix in RULES:
        hits = [{"address": r["address"], "what": message} for r in found if (message := check(r))]
        if hits:
            findings.append({"rule": rule, "title": title, "why": why, "fix": fix, "hits": hits})
        else:
            passed.append(title)
    return {"findings": findings, "passed": passed, "resources": len(found), "blocked": bool(findings)}


def zone_loss(plan: dict) -> list[dict]:
    """What keeps working at the moment one availability zone fails, read from the plan."""
    found = resources(plan)
    rows = []
    for r in found:
        a = r["after"]
        if r["type"] == "aws_ecs_service":
            n = a.get("desired_count") if isinstance(a.get("desired_count"), int) else 0
            ok = n >= 2
            text = f"{n} copies across two zones: at least one keeps running" if ok else "1 copy: if it sits in the lost zone, this step stops until a new one starts"
            rows.append({"part": f"{a.get('name')} service", "ok": ok, "what": text})
        elif r["type"] == "aws_db_instance":
            ok = bool(a.get("multi_az"))
            days = a.get("backup_retention_period")
            text = "fails over to the standby" if ok else f"no standby: restore from backup ({days} day(s) kept) while transfers wait"
            rows.append({"part": f"{a.get('identifier')} database", "ok": ok, "what": text})
    return rows


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m changereview.gate plan.json", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as handle:
            result = review(json.load(handle))
    except (OSError, ValueError) as exc:
        print(f"cannot check the plan: {exc}", file=sys.stderr)
        return 2
    for finding in result["findings"]:
        for hit in finding["hits"]:
            print(f"BLOCK {finding['rule']}: {hit['address']} {hit['what']}")
    print(f"{len(result['passed'])} of {len(RULES)} checks passed over {result['resources']} resources")
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
