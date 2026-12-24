"""The same tuned policy as Security & Compliance PowerShell, and as a handoff runbook for operations."""

from .engine import BY_ID, STAGE_NAMES, simulate

MODE = {"audit": "TestWithoutNotifications", "tip": "TestWithNotifications",
        "override": "Enable", "block": "Enable"}
LOCATION = {"endpoint": "-EndpointDlpLocation All", "exchange": "-ExchangeLocation All",
            "sharepoint": "-SharePointLocation All -OneDriveLocation All"}
ENDPOINT_SETTING = {"usb": "RemovableMedia", "cloud": "CloudEgress", "ai": "PasteToBrowser"}


def powershell(policy_id: str, config: dict) -> str:
    p = BY_ID[policy_id]
    cfg = simulate(policy_id, config)["config"]
    stage = cfg["stage"]
    lines = [
        "# Generated text. Review it and run it in a test tenant first.",
        f'New-DlpCompliancePolicy -Name "{p["name"]}" {LOCATION[p["workload"]]} -Mode {MODE[stage]}',
        "",
        f'New-DlpComplianceRule -Name "{p["name"]} rule" -Policy "{p["name"]}" `',
        f'  -ContentContainsSensitiveInformation @{{Name="{p["sit"]}"; minCount="{cfg["min_count"]}"; '
        f'minconfidence="{cfg["min_confidence"]}"}} `',
    ]
    if p["workload"] == "endpoint":
        action = {"audit": "Audit", "tip": "Audit", "override": "Warn", "block": "Block"}[stage]
        lines.append(f'  -EndpointDlpRestrictions @(@{{Setting="{ENDPOINT_SETTING[p["channel"]]}"; '
                     f'Value="{action}"}}) `')
    elif stage in ("override", "block"):
        lines.append("  -BlockAccess $true `")
        if stage == "override":
            lines.append("  -NotifyAllowOverride WithJustification `")
    lines.append("  -NotifyUser LastModifier -GenerateIncidentReport SiteAdmin")
    if p["custom"]:
        lines += ["", f'# "{p["sit"]}" is a custom sensitive information type: create it before this rule.']
    for e in p["exceptions"]:
        if e["id"] in cfg["exceptions"]:
            lines.append(f"# Exception to add as a rule condition: {e['label']}")
    return "\n".join(lines) + "\n"


def runbook(policy_id: str, config: dict, approver: str = "", rollback: str = "") -> str:
    p = BY_ID[policy_id]
    r = simulate(policy_id, config)
    chosen = [e["label"] for e in p["exceptions"] if e["id"] in r["config"]["exceptions"]]
    precision = "no matches" if r["precision"] is None else f"{r['precision']:.0%}"
    return "\n".join([
        f"# Runbook: {p['name']}",
        "",
        f"- Stage: {STAGE_NAMES[r['config']['stage']]}",
        f"- Detects: {p['sit']}, at least {r['config']['min_count']} match(es) "
        f"at {r['config']['min_confidence']}% confidence",
        f"- Owner: {p['owner']}",
        f"- Approves exceptions: {approver.strip() or 'not named yet'}",
        f"- Exceptions: {'; '.join(chosen) or 'none'}",
        f"- Rollback trigger: {rollback.strip() or 'not written yet'}",
        "- Rollback: set the policy back one stage, record why, tell the owner",
        "",
        "## Last fourteen days replayed",
        f"- Matches {r['matched']}, real leaks {r['caught']}, false positives {r['false_positives']}",
        f"- Precision {precision}, real leaks not matched {r['missed']}",
        "",
        "## Triage",
        "1. Security Operations reads the event, the destination and the user's justification.",
        "2. Real leak: contain, then escalate to Legal and the owner the same day.",
        "3. False positive: record the pattern. Two in a week open a tuning change.",
        "",
    ])
