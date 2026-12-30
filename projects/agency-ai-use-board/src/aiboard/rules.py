"""Deterministic checks. No model is called: the same inventory always gives the same result."""

from collections import Counter

from .data import APPROVED_PLATFORMS, CAPABILITIES, PLATFORMS

# id, control, severity, NIST AI RMF function (our mapping), applies(use), title, plain meaning, condition to close it
RULES = [
    ("GOV-1", "owner", "block", "Govern", lambda u: True,
     "No named owner", "Nobody answers for what this system does.", "Name an accountable owner"),
    ("GOV-2", "risk_assessed", "block", "Map", lambda u: True,
     "No risk assessment", "Nobody has written down what can go wrong.", "Complete the AI risk assessment"),
    ("GOV-3", "human_review", "block", "Manage", lambda u: u["affects_people"],
     "Affects people, no human review", "A person's benefit or standing could change on the system's word alone.",
     "A trained person reviews each output before it takes effect"),
    ("GOV-4", "privacy_assessed", "block", "Map", lambda u: u["data"] in ("personal", "health"),
     "Sensitive data, no privacy assessment", "Personal or health data is used without a privacy review.",
     "Complete the privacy impact assessment"),
    ("GOV-5", "monitored", "fix", "Measure", lambda u: u["stage"] != "planned" or u["affects_people"],
     "No monitoring of results", "A drop in quality or an unfair pattern would go unnoticed.",
     "Measure accuracy and differences between groups every month"),
    ("EA-1", "sso", "fix", "Govern", lambda u: True,
     "Not on agency sign-on", "Leavers may keep access.", "Connect to agency single sign-on"),
    ("EA-2", "central_logs", "fix", "Measure", lambda u: True,
     "No central logs", "Security staff cannot see who did what.", "Send audit logs to the central log store"),
    ("EA-3", "standard_api", "fix", "Manage", lambda u: True,
     "No standard interface", "Replacing or connecting it will need custom work.", "Offer the agency's standard API"),
]
DECISIONS = {"approve": "Approve", "conditions": "Approve with conditions", "return": "Return to the team"}


def findings(use: dict) -> list[dict]:
    out = [
        {"id": rid, "control": c, "severity": sev, "function": fn, "title": t, "meaning": m, "condition": cond}
        for rid, c, sev, fn, applies, t, m, cond in RULES
        if applies(use) and not use[c]
    ]
    if use["platform"] not in APPROVED_PLATFORMS:
        sensitive = use["data"] in ("personal", "health")
        out.append({
            "id": "EA-4", "control": None, "severity": "block" if sensitive else "fix", "function": "Govern",
            "title": "Platform is not on the approved list",
            "meaning": f"It runs on: {PLATFORMS[use['platform']]}. The enterprise security baseline does not cover it.",
            "condition": "Move to an approved agency platform, or record an exception",
        })
    return sorted(out, key=lambda f: (f["severity"] != "block", f["id"]))


def recommendation(found: list[dict]) -> str:
    if any(f["severity"] == "block" for f in found):
        return "return"
    return "conditions" if found else "approve"


def landscape(uses: list[dict]) -> dict:
    assessed = []
    for u in uses:
        found = findings(u)
        assessed.append({**u, "findings": found, "recommendation": recommendation(found)})
    shared = []
    for cap, n in Counter(u["capability"] for u in uses).most_common():
        offices = sorted({u["office"] for u in uses if u["capability"] == cap})
        platforms = sorted({PLATFORMS[u["platform"]] for u in uses if u["capability"] == cap})
        if len(offices) > 1:
            shared.append({"capability": CAPABILITIES[cap], "uses": n, "offices": offices, "platforms": platforms})
    live = [a for a in assessed if a["stage"] != "planned"]
    return {
        "uses": assessed,
        "shared": shared,
        "counts": {
            "uses": len(uses),
            "offices": len({u["office"] for u in uses}),
            "affects_people": sum(u["affects_people"] for u in uses),
            "running_with_blockers": sum(a["recommendation"] == "return" for a in live),
        },
    }


def brief(uses: list[dict], decisions: dict) -> str:
    view = landscape(uses)
    c = view["counts"]
    lines = [
        "AI use in the agency (made-up data)",
        f"{c['uses']} uses in {c['offices']} offices. {c['affects_people']} can affect a person's benefits or standing.",
        f"{c['running_with_blockers']} already running or in pilot have a problem that must be fixed first.",
        "",
        "Fix first:",
    ]
    worst = [a for a in view["uses"] if a["recommendation"] == "return" and a["stage"] != "planned"]
    worst.sort(key=lambda a: (not a["affects_people"], a["stage"] != "production", a["id"]))
    for a in worst[:3]:
        lines.append(f"- {a['name']} ({a['office']}, {a['stage']}): {a['findings'][0]['meaning']}")
    if not worst:
        lines.append("- Nothing running has a blocking problem.")
    if view["shared"]:
        s = view["shared"][0]
        lines += ["", f"Build once: {s['capability'].lower()} is being done {s['uses']} times by {len(s['offices'])} offices."]
    decided = [f"- {a['name']}: {DECISIONS[decisions[a['id']]]}" for a in view["uses"] if a["id"] in decisions]
    if decided:
        lines += ["", "Board decisions so far:", *decided]
    return "\n".join(lines)
