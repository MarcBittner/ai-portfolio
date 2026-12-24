"""The decision record, written from the trace so that it cannot say more than the trace does."""

from __future__ import annotations

CONTROLS = {
    "recorded": "SOC 2 CC7.2, ISO 27001 A.8.15, HIPAA 164.312(b)",
    "delivered": "SOC 2 CC7.2, ISO 27001 A.8.15",
    "complete": "SOC 2 CC7.2, ISO 27001 A.8.15, HIPAA 164.312(b)",
    "locked": "ISO 27001 A.8.15 (protection of logs)",
    "retained": "Your retention policy, HIPAA 164.316(b)(2) where it is applied to logs",
    "tamper": "SOC 2 CC6.1, ISO 27001 A.8.15",
    "proof": "SOC 2 CC7.3, ISO 27001 A.8.15",
}


def write(result: dict, required_days: int, window_day: int) -> str:
    plan = result["backlog"]
    applied = [i for i in plan if i["id"] in result["applied"]]
    open_items = [i for i in plan if i["id"] not in result["applied"]]
    out = [
        "# Decision record: audit logging architecture",
        "",
        "Status: proposed. Written from a Terraform plan, not from the running account.",
        "",
        "## Context",
        f"Required retention {required_days} days. Day {window_day} of the audit window. "
        f"Threat considered: {result['principal']}.",
        result["verdict"]["headline"],
        *[f"- {line}" for line in result["verdict"]["lines"]],
        "",
        "## Decision",
    ]
    out += [f"- {i['title']}. Trade-off: {i['tradeoff']}" for i in applied] or ["- No change yet."]
    out += ["", "## Sequence still open"]
    out += [f"- Sprint {i['sprint']}: {i['title']} ({i['days']:g} engineer-days). {i['cost_of_waiting']}"
            for i in open_items] or ["- Nothing."]
    out += ["", "## Residual gaps"]
    gaps = [f"- {r['label']}, {k}: {c['why']}" for r in result["rows"]
            for k, c in r["cells"].items() if c["status"] != "pass"]
    out += gaps or ["- None found in the plan."]
    out += ["", "## Evidence to collect (typical mapping, confirm with compliance)"]
    for column in result["columns"]:
        cell = result["rows"][0]["cells"][column["id"]]
        out.append(f"- {column['label']}: `{cell['evidence']}` ({CONTROLS[column['id']]})")
    return "\n".join(out) + "\n"
