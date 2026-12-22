"""Which directory group may call which MCP tool, and the protocol a change must pass."""

import hashlib
import json

from .data import GROUPS

TOOLS = {
    "supplier_spend": {
        "description": "Total spend per mastered supplier",
        "gxp": False,
    },
    "supplier_bank_details": {
        "description": "Bank account on file for each mastered supplier",
        "gxp": False,
    },
    "site_enrollment": {
        "description": "Trial sites with status and enrolled participants",
        "gxp": True,
    },
}

BASELINE = {
    "grp-clinical-ops": ["site_enrollment"],
    "grp-finance": ["supplier_spend", "supplier_bank_details"],
    "grp-service-desk": [],
}

CHANGES = {
    "clin-spend": {
        "title": "CHG-118: let clinical operations see supplier spend",
        "why": "Trial budget owners need spend by supplier. No bank details.",
        "add": [("grp-clinical-ops", "supplier_spend")],
    },
    "helpdesk-all": {
        "title": "CHG-119: give the service desk every tool for troubleshooting",
        "why": "Tickets take too long when the desk cannot see what the user sees.",
        "add": [("grp-service-desk", t) for t in TOOLS],
    },
    "fin-enrol": {
        "title": "CHG-120: let finance see site enrollment for accruals",
        "why": "Month-end accruals are estimated from enrolled participants. Touches clinical trial data.",
        "add": [("grp-finance", "site_enrollment")],
    },
}

# Separation rules that hold whatever a change asks for.
NEVER = {
    "grp-service-desk": ["supplier_spend", "supplier_bank_details", "site_enrollment"],
    "grp-clinical-ops": ["supplier_bank_details"],
}
MUST = {"grp-finance": ["supplier_spend"], "grp-clinical-ops": ["site_enrollment"]}


def apply(current: dict, change_id: str) -> dict:
    out = {g: list(t) for g, t in current.items()}
    for group, tool in CHANGES[change_id]["add"]:
        if tool not in out[group]:
            out[group].append(tool)
    return out


def fingerprint(policy: dict) -> str:
    canon = json.dumps({g: sorted(t) for g, t in policy.items()}, sort_keys=True)
    return hashlib.sha256(canon.encode()).hexdigest()[:12]


def run_protocol(policy: dict) -> list[dict]:
    results = []
    for n, (group, banned) in enumerate(NEVER.items(), 1):
        leaked = sorted(set(banned) & set(policy[group]))
        results.append({
            "id": f"OQ-{n:02d}",
            "requirement": f"{GROUPS[group]} must not reach: {', '.join(banned)}",
            "passed": not leaked,
            "observed": f"reaches {', '.join(leaked)}" if leaked else "reaches none of them",
        })
    for n, (group, needed) in enumerate(MUST.items(), len(NEVER) + 1):
        missing = sorted(set(needed) - set(policy[group]))
        results.append({
            "id": f"OQ-{n:02d}",
            "requirement": f"{GROUPS[group]} keeps: {', '.join(needed)}",
            "passed": not missing,
            "observed": f"lost {', '.join(missing)}" if missing else "still allowed",
        })
    return results


def is_gxp(change_id: str) -> bool:
    return any(TOOLS[tool]["gxp"] for _, tool in CHANGES[change_id]["add"])


def terraform(change_id: str) -> str:
    """The change as it would be reviewed in source control."""
    blocks = []
    for group, tool in CHANGES[change_id]["add"]:
        label = group.removeprefix("grp-").replace("-", "_")
        blocks.append(
            f'+ resource "okta_app_group_assignment" "{label}_{tool}" {{\n'
            f"+   app_id   = okta_app_oauth.mcp_{tool}.id\n"
            f"+   group_id = okta_group.{label}.id\n"
            "+ }"
        )
    return "\n".join(blocks)
