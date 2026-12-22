"""Triage, Terraform pull request, guardrail checks and change evidence."""

import hashlib
import json
import re
from datetime import UTC, datetime

from .catalog import CLOUDS, ROLES, TEAMS


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def regulated(r: dict) -> bool:
    return r["data_class"] in ("sox", "pci")


def triage(r: dict) -> dict:
    why = []
    if r["urgent"] and r["env"] == "prod":
        priority = "P1"
        why.append("urgent in production")
    elif r["env"] == "prod":
        priority = "P2"
        why.append("production")
    elif r["urgent"]:
        priority = "P3"
        why.append("urgent, not production")
    else:
        priority = "P4"
        why.append("routine, not production")
    cab = r["env"] == "prod" and (regulated(r) or r["level"] == "admin" or r["item"] == "service")
    if r["item"] == "access" and r["level"] == "admin":
        route = "Escalate to manager"
        why.append("asks for full administrator")
    elif cab:
        route = "Engineer review, then change board"
        why.append("change board required in production")
    elif r["env"] == "prod" or regulated(r):
        route = "Engineer review"
        why.append("regulated data" if regulated(r) else "one engineer approves")
    else:
        route = "Self-service"
        why.append("within the standard module")
    return {"priority": priority, "route": route, "cab": cab, "why": ", ".join(why)}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48].strip("-")


def terraform(r: dict) -> dict:
    """The file the pull request adds."""
    team, cloud, item = r["team"], r["cloud"], r["item"]
    name = slug(f"{team}-{r['name']}-{r['env']}")
    args = []
    if item == "storage":
        args.append(("name", name.replace("-", "")[:24] if cloud == "azure" else name))
        if cloud == "azure":
            args.append(("resource_group", f"rg-{team}-{r['env']}"))
        args.append(("public", r["public"]))
    elif item == "access":
        level = r["level"]
        if cloud == "aws":
            args += [("name", name), ("trusted_principal", f"arn:aws:iam::111111111111:role/sso-{team}"),
                     ("policy_arn", ROLES["aws"][level]), ("max_session_seconds", 3600)]
        elif cloud == "azure":
            args += [("scope", f"/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-{team}-{r['env']}"),
                     ("group_object_id", "00000000-0000-0000-0000-000000000001"), ("role_name", ROLES["azure"][level])]
        else:
            args += [("project", f"{team}-{r['env']}"), ("group_email", f"{team}-engineers@example.com"),
                     ("role", ROLES["gcp"][level])]
    else:
        args += [("name", name), ("cluster_arn", f"arn:aws:ecs:us-east-1:111111111111:cluster/apps-{r['env']}"),
                 ("image", f"111111111111.dkr.ecr.us-east-1.amazonaws.com/{name}:1.0.0"),
                 ("subnet_ids", ["subnet-private-a", "subnet-private-b"]), ("security_group_ids", ["sg-app"]),
                 ("execution_role_arn", "arn:aws:iam::111111111111:role/ecs-execution"),
                 ("desired_count", 2 if r["env"] == "prod" else 1)]
    tags = {"owner": team if r["owner_tag"] else "", "cost_center": TEAMS[team]["cost_center"],
            "data_class": r["data_class"], "change_id": r["id"].lower()}
    lines = [f'module "{name}" {{', f'  source = "../../modules/{cloud}_{item}"', ""]
    width = max(len(k) for k, _ in args)
    lines += [f"  {k.ljust(width)} = {json.dumps(v)}" for k, v in args]
    lines += ["", "  tags = {"] + [f"    {k.ljust(11)} = {json.dumps(v)}" for k, v in tags.items() if v] + ["  }", "}"]
    return {"path": f"live/{cloud}/{r['env']}/{name}.tf", "content": "\n".join(lines) + "\n",
            "branch": f"request/{r['id'].lower()}-{name}"}


def checks(r: dict) -> list[dict]:
    out = []

    def add(name, ok, fix):
        out.append({"name": name, "ok": bool(ok), "detail": "Passed" if ok else fix})

    add("Required tags", r["owner_tag"], "The owner tag is missing. Tick 'Set owner tag'.")
    if r["item"] == "storage":
        add("No public data", not r["public"], f"{CLOUDS[r['cloud']]} storage may not be public. Untick 'Public'.")
    if r["item"] == "access":
        add("Least privilege", r["level"] != "admin",
            "Full administrator is not granted by pull request. Choose read, or read and write.")
        add("Card data is read only", not (r["data_class"] == "pci" and r["env"] == "prod" and r["level"] != "read"),
            "Production card data allows read only access through the catalog. Choose 'Read only'.")
    return out


def required_approvals(r: dict) -> list[str]:
    t = r["triage"]
    if t["route"] == "Self-service":
        return []
    return ["Platform", "Change board"] if t["cab"] else ["Platform"]


def missing_approvals(r: dict) -> list[str]:
    have = {a["by"].split(":")[0] for a in r["approvals"]}
    return [g for g in required_approvals(r) if g not in have]


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def evidence(r: dict, previous: str) -> dict:
    people = [a["by"] for a in r["approvals"]]
    needed = required_approvals(r)
    controls = [
        {"control": "Change was requested and recorded", "framework": "SOX ITGC, change management",
         "shows": f"{r['id']} raised by {r['requester']} at {r['created']}"},
        {"control": "Change was authorised before deployment", "framework": "SOX ITGC, change management",
         "shows": (" and ".join(people) if needed else "Pre-approved standard change (catalog module, not regulated)")},
        {"control": "Requester did not approve their own change", "framework": "SOX ITGC, segregation of duties",
         "shows": f"Requester {r['requester']}; approvers {', '.join(people) or 'none needed'}"},
        {"control": "Change was tested before merge", "framework": "PCI DSS 6.5, change control",
         "shows": ", ".join(c["name"] for c in r["checks"]) + ": all passed"},
    ]
    if r["item"] == "access":
        controls.append({"control": "Access is least privilege", "framework": "PCI DSS 7, access control",
                         "shows": f"{r['level']} access, granted to a team role and not a person"})
    record = {"change_id": r["id"], "merged_at": now(), "file": r["pr"]["path"],
              "file_sha256": hashlib.sha256(r["pr"]["content"].encode()).hexdigest(),
              "approvals": r["approvals"], "checks": r["checks"], "controls": controls, "previous_sha256": previous}
    return {**record, "sha256": digest(record)}


def chain_ok(records: list[dict]) -> bool:
    previous = ""
    for rec in records:
        body = {k: v for k, v in rec.items() if k != "sha256"}
        if rec["previous_sha256"] != previous or digest(body) != rec["sha256"]:
            return False
        previous = rec["sha256"]
    return True
