"""Usage, reservation, tagging, placement and Terraform plan checks. Pure functions."""

import copy
import json

from . import data

LEVELS = ("IL2", "IL4", "IL5")


def resources(tag_fixes: dict, moves: dict) -> list[dict]:
    rows = copy.deepcopy(data.RESOURCES)
    for row in rows:
        row["tags"].update({k: v for k, v in tag_fixes.get(row["id"], {}).items() if v})
        target = moves.get(row["id"])
        if target:
            cloud, level = target.split(" ")
            old = data.LEVEL_PRICE[row["env"].split(" ")[1]]
            row["cost_to_date"] = round(row["cost_to_date"] * data.LEVEL_PRICE[level] / old)
            row["env"] = f"{cloud} {level}"
    return rows


def project(cost_to_date: float) -> int:
    return round(cost_to_date * data.DAYS_IN_MONTH / data.DAYS_ELAPSED)


def usage(rows: list[dict]) -> list[dict]:
    out = []
    for wo, name in [*data.WORK_ORDERS.items(), ("Untagged", "No WorkOrder tag")]:
        mine = [r for r in rows if r["tags"].get("WorkOrder", "Untagged") == wo]
        if not mine:
            continue
        cost = sum(r["cost_to_date"] for r in mine)
        out.append(
            {
                "work_order": wo,
                "name": name,
                "vcpu_hours": sum(r["vcpu_hours"] for r in mine),
                "storage_tb": round(sum(r["storage_tb"] for r in mine), 1),
                "cost_to_date": cost,
                "projected": project(cost),
            }
        )
    return out


def reservations(rows: list[dict]) -> list[dict]:
    out = []
    for res in data.RESERVATIONS:
        used = sum(
            r["vcpu_hours"]
            for r in rows
            if r["cloud"] == res["cloud"] and r["tags"].get("WorkOrder") == res["work_order"]
        )
        projected = project(used)
        gap = res["committed_vcpu_hours"] - projected
        out.append(
            {
                **res,
                "used_to_date": used,
                "projected_vcpu_hours": projected,
                "utilization_pct": round(100 * projected / res["committed_vcpu_hours"]),
                "unused_dollars": round(max(gap, 0) * res["rate"]),
                "over_commit_hours": max(-gap, 0),
            }
        )
    return out


def tagging(rows: list[dict]) -> dict:
    bad = []
    for r in rows:
        missing = [t for t in data.REQUIRED_TAGS if not r["tags"].get(t)]
        if missing:
            bad.append({"id": r["id"], "cloud": r["cloud"], "missing": missing, "data_level": r["data_level"], "cost_to_date": r["cost_to_date"]})
    total = sum(r["cost_to_date"] for r in rows)
    unattributed = sum(r["cost_to_date"] for r in rows if not r["tags"].get("WorkOrder"))
    return {
        "compliant": len(rows) - len(bad),
        "total": len(rows),
        "non_compliant": bad,
        "unattributed_dollars": unattributed,
        "attributed_pct": round(100 * (total - unattributed) / total, 1),
    }


def tag_patch(tag_fixes: dict) -> str:
    blocks = []
    for rid, tags in sorted(tag_fixes.items()):
        lines = "".join(f"    {k} = {json.dumps(v)}\n" for k, v in sorted(tags.items()) if v)
        if lines:
            blocks.append(f"  {json.dumps(rid)} = {{\n{lines}  }}\n")
    return "locals {\n  tag_fixes = {\n" + "".join("  " + b.replace("\n", "\n  ").rstrip(" ") for b in blocks) + "  }\n}\n"


def placement(rows: list[dict]) -> list[dict]:
    """A workload may run at or above its data's impact level, never below; the lowest allowed level is cheapest."""
    out = []
    for r in rows:
        cloud, level = r["env"].split(" ")
        need = r["data_level"]
        if level == need:
            continue
        below = LEVELS.index(level) < LEVELS.index(need)
        new_cost = r["cost_to_date"] * data.LEVEL_PRICE[need] / data.LEVEL_PRICE[level]
        out.append(
            {
                "id": r["id"],
                "data_level": need,
                "env": r["env"],
                "status": "violation" if below else "overpaying",
                "move_to": f"{cloud} {need}",
                "monthly_change": project(new_cost) - project(r["cost_to_date"]),
            }
        )
    return out


def _finding(address, control, severity, problem, fix):
    return {"address": address, "control": control, "severity": severity, "problem": problem, "fix": fix}


def _as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def check_plan(plan: dict) -> list[dict]:
    """Checks `terraform show -json` output. Raises ValueError if it is not a plan."""
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list):
        raise ValueError("Not a Terraform plan: no resource_changes list.")  # noqa: TRY004
    found = []
    for rc in changes:
        try:
            address, kind, after = rc["address"], rc["type"], rc["change"]["after"] or {}
            found += _check_resource(address, kind, after)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"Could not read a resource in the plan ({type(exc).__name__}: {exc}).") from exc
    order = {"high": 0, "medium": 1}
    return sorted(found, key=lambda f: order[f["severity"]])


def _check_resource(address: str, kind: str, after: dict) -> list[dict]:
    found = []
    if kind in ("aws_security_group_rule", "aws_security_group"):
        rules = [after] if kind == "aws_security_group_rule" else after.get("ingress") or []
        for rule in rules:
            if rule.get("type", "ingress") == "ingress" and "0.0.0.0/0" in (rule.get("cidr_blocks") or []):
                found.append(
                    _finding(address, "SC-7", "high", f"Port {rule.get('from_port')} is open to the internet.",
                             "Limit cidr_blocks to the VPN address range.")
                )
    if kind in ("aws_iam_policy", "aws_iam_role_policy"):
        statements = _as_list(json.loads(after.get("policy") or "{}").get("Statement", []))
        for st in statements:
            if st.get("Effect") == "Allow" and "*" in _as_list(st.get("Action")):
                found.append(
                    _finding(address, "AC-6", "high", "Policy allows every action.",
                             "List the actions the role needs.")
                )
    if kind == "aws_vpc_peering_connection":
        tags = after.get("tags") or {}
        levels = {tags.get("SourceLevel"), tags.get("PeerLevel")}
        if "IL5" in levels and len(levels) > 1:
            found.append(
                _finding(address, "AC-4", "high", "VPC peering joins IL5 to a lower level with no cross-domain control.",
                         "Remove the peering and route through an approved cross-domain solution.")
            )
    if kind == "azurerm_storage_account":
        if after.get("min_tls_version") in ("TLS1_0", "TLS1_1"):
            found.append(
                _finding(address, "SC-8", "medium", "Storage accepts TLS older than 1.2.",
                         'Set min_tls_version = "TLS1_2".')
            )
        if after.get("public_network_access_enabled"):
            found.append(
                _finding(address, "SC-7", "medium", "Storage is reachable from the public network.",
                         "Set public_network_access_enabled = false and use a private endpoint.")
            )
    return found


def poam_csv(findings: list[dict]) -> str:
    def cell(v):
        return '"' + str(v).replace('"', '""') + '"'

    head = "id,control,severity,resource,weakness,planned_fix,status"
    body = [
        ",".join(map(cell, [f"POAM-{i:03d}", f["control"], f["severity"], f["address"], f["problem"], f["fix"], "Open"]))
        for i, f in enumerate(findings, 1)
    ]
    return "\n".join([head, *body]) + "\n"


def report_markdown(state: dict) -> str:
    t = state["tagging"]
    out = [
        f"# Cloud Security and Performance Optimization Report: {data.MONTH}",
        f"Month to date: day {data.DAYS_ELAPSED} of {data.DAYS_IN_MONTH}. All figures are invented sample data.",
        "",
        "## Compute and storage by Work Order",
        "| Work Order | vCPU hours | Storage TB | Cost to date | Projected |",
        "|---|---|---|---|---|",
        *[
            f"| {u['work_order']} | {u['vcpu_hours']:,} | {u['storage_tb']} | ${u['cost_to_date']:,} "
            f"| ${u['projected']:,} |"
            for u in state["usage"]
        ],
        "",
        "## Reservations against projected use",
        *[
            f"- {r['work_order']} ({r['cloud']}): {r['utilization_pct']}% used, ${r['unused_dollars']:,} unused, "
            f"{r['over_commit_hours']:,} vCPU hours over commitment"
            for r in state["reservations"]
        ],
        "",
        "## Tagging compliance",
        (f"{t['compliant']} of {t['total']} resources carry all required tags. "
         f"{t['attributed_pct']}% of cost is assigned to a Work Order."),
        *[f"- {n['id']}: missing {', '.join(n['missing'])}" for n in t["non_compliant"]],
        "",
        "## Workload placement (IL2 / IL4 / IL5)",
        *(
            [
                f"- {p['id']}: {p['status']}, {p['data_level']} data in {p['env']}; move to {p['move_to']} "
                f"({p['monthly_change']:+,} USD per month)"
                for p in state["placement"]
            ]
            or ["Every workload runs at its data's impact level."]
        ),
        "",
        "## Open items from the Terraform plan (POA&M)",
        *(
            [f"- {f['control']} {f['severity']}: {f['address']}: {f['problem']}" for f in state["findings"]]
            or ["No findings."]
        ),
    ]
    return "\n".join(out) + "\n"
