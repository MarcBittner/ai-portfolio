import json
from datetime import date

TODAY = date(2026, 3, 2)
LEFT = {"d.hale"}
# name, owner, used by, made on, spend, cap, limit declared, limit live, model approved, model used, group
_ROWS = [
    ("svc-tax-automation-prod", "r.okafor", "Alteryx Server schedule", "2026-01-12", 410, 600, 380, 380, "small", "small", "sg-ai-tax-automation"),
    ("svc-audit-sampling", "d.hale", "KNIME executor", "2025-09-03", 120, 300, 60, 60, "small", "small", "sg-ai-audit-analytics"),
    ("svc-audit-summaries", "j.moreau", "KNIME executor", "2025-10-20", 940, 500, 100, 600, "small", "large", "sg-ai-audit-analytics"),
    ("svc-labs-scratch", "", "a laptop", "2025-11-30", 75, 100, 50, 50, "small", "small", ""),
    ("svc-tax-intake-dev", "s.devi", "CI pipeline", "2026-02-09", 18, 100, 30, 30, "small", "small", "sg-ai-tax-automation"),
]
FIELDS = ("name", "owner", "used_by", "created", "spend_usd", "cap_usd", "rpm_declared", "rpm_live", "approved",
          "model", "group")


def keys():
    return [dict(zip(FIELDS, row)) for row in _ROWS]


def findings(estate):
    out = []
    for k in estate:
        def add(rule, severity, found, action, k=k):
            out.append({"id": f"{k['name']}:{rule}", "key": k["name"], "rule": rule, "severity": severity,
                        "found": found, "action": action})

        if k.get("revoked"):
            continue
        if k["owner"] in LEFT:
            add("leaver", "high", f"Owner {k['owner']} is disabled in the directory",
                "Move to a current owner and rotate the key")
        if not k["owner"]:
            add("orphan", "high", "No owner and no directory group", "Revoke the key")
        age = (TODAY - date.fromisoformat(k["created"])).days
        if age > 90:
            add("age", "medium", f"Key is {age} days old, the limit is 90", "Rotate the key")
        if k["rpm_live"] != k["rpm_declared"]:
            add("drift", "medium", f"Live limit {k['rpm_live']}/min, declared {k['rpm_declared']}/min",
                "Set the declared limit again")
        if k["model"] != k["approved"]:
            add("model", "high", f"Calls the {k['model']} model, approved for {k['approved']}",
                "Limit model access to the approved model")
        if k["spend_usd"] > k["cap_usd"]:
            add("spend", "medium", f"Spent ${k['spend_usd']} against a cap of ${k['cap_usd']}",
                "Turn on the hard cap and tell the owner")
    return out


def apply(estate, ids):
    """A simulated change to the made-up estate."""
    orphans = {i.split(":")[0] for i in ids if i.endswith(":orphan")}
    for k in estate:
        done = {i.split(":")[1] for i in ids if i.split(":")[0] == k["name"]}
        if k["name"] in orphans:
            k["revoked"] = True
        if "leaver" in done:
            k["owner"] = "k.tan"
        if done & {"leaver", "age"}:
            k["created"] = TODAY.isoformat()
        if "drift" in done:
            k["rpm_live"] = k["rpm_declared"]
        if "model" in done:
            k["model"] = k["approved"]
        if "spend" in done:
            k["spend_usd"] = k["cap_usd"]
    return estate


def script(found):
    plan = json.dumps([{"key": f["key"], "rule": f["rule"], "action": f["action"]} for f in found], indent=2)
    return f'''param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$plan = @'
{plan}
'@ | ConvertFrom-Json

foreach ($step in $plan) {{
    if (-not $Apply) {{ Write-Output "WOULD  $($step.key): $($step.action)"; continue }}
    throw "Connect your vendor admin API and vault here before using -Apply."
}}
'''
