"""Everything that decides: evidence chain, severity, timeline, approvals, metrics. No model is called here."""

import hashlib
import json
import re
from statistics import median

from ircmd.data import ACTIONS, CLOCKS, HISTORY, SCENARIOS, TOOLS

INJECTION = re.compile(r"(ignore (all|previous)|system:|assistant,|close the incident|delete the audit)", re.I)
CAUSES = {
    "credential_exposed": "A long-lived credential was exposed in a place anyone could read",
    "malware": "Malicious code on an endpoint took a live session",
    "approved_change": "An approved change, not an attack",
}
CORRECTIVE = {
    "credential_exposed": [("Replace long-lived CI keys with short-lived federated tokens", "Platform"), ("Block pushes that contain secrets, with a test that proves it", "Developer tooling")],
    "malware": [("Allow-list browser extensions on finance laptops", "IT"), ("Bind sessions to the device so a copied cookie fails", "Identity")],
    "approved_change": [("Feed approved change windows into the alert so this one is suppressed", "Detection engineering")],
}
DEFAULT_ORDER = ["cloud_audit", "identity", "change_records", "endpoint", "storage_access", "app_logs", "threat_intel"]


def digest(prev: str, item: dict) -> str:
    body = json.dumps({k: item[k] for k in ("id", "time", "tool", "text", "collected_by")}, sort_keys=True)
    return hashlib.sha256((prev + body).encode()).hexdigest()


def collect(case: dict, tool: str, chosen_by: str) -> list[dict]:
    """Run one read-only collector and append what it returns to the hash chain."""
    if tool not in TOOLS:
        raise ValueError("unknown tool")
    if tool in case["tools_run"]:
        raise ValueError("tool already run")
    case["tools_run"].append(tool)
    new = []
    for raw in SCENARIOS[case["scenario"]]["evidence"]:
        if raw["tool"] != tool:
            continue
        item = {"id": f"E{len(case['evidence']) + 1}", "time": raw["time"], "tool": tool, "text": raw["text"],
                "collected_by": chosen_by, "signal": raw["facts"]["signal"], "records": raw["facts"].get("records", 0),
                "injection": bool(INJECTION.search(raw["text"]))}
        prev = case["evidence"][-1]["hash"] if case["evidence"] else ""
        item["hash"] = digest(prev, item)
        case["evidence"].append(item)
        new.append(item)
    audit(case, chosen_by, f"ran {tool}: {len(new)} item(s)" + (" including text that tries to give instructions" if any(i["injection"] for i in new) else ""))
    return new


def verify_chain(evidence: list[dict]) -> str:
    """Empty string when intact, else the first item that no longer matches."""
    prev = ""
    for item in evidence:
        if digest(prev, item) != item["hash"]:
            return item["id"]
        prev = item["hash"]
    return ""


def audit(case: dict, who: str, what: str) -> None:
    case["audit"].append({"n": len(case["audit"]) + 1, "who": who, "what": what})


def new_case(scenario: str) -> dict:
    if scenario not in SCENARIOS:
        raise ValueError("unknown scenario")
    return {"scenario": scenario, "tools_run": [], "evidence": [], "audit": [], "actions": {}}


def remaining(case: dict) -> list[str]:
    return [t for t in DEFAULT_ORDER if t not in case["tools_run"]]


def assess(case: dict) -> dict:
    signals = {e["signal"] for e in case["evidence"]}
    records = max([e["records"] for e in case["evidence"]] + [0])
    hostile = signals & {"privilege_use", "session_reuse", "persistence_attempt", "malware", "known_bad"}
    cause, confidence = "unknown", "none"
    for c in ("credential_exposed", "malware"):
        if c in signals:
            cause, confidence = c, "high" if len(hostile) >= 2 else "medium"
            break
    if cause == "unknown" and "approved_change" in signals:
        cause, confidence = "approved_change", "high" if "expected_activity" in signals else "medium"
    if cause == "approved_change" and not hostile:
        sev, why = "SEV4", "matches an approved change; no hostile signal"
    elif "data_access" in signals:
        sev, why = "SEV1", f"customer data read ({records:,} objects)"
    elif hostile:
        sev, why = "SEV2", "hostile access confirmed; no customer data read in the evidence so far"
    else:
        sev, why = "SEV3", "not enough evidence yet; treat as a live incident"
    gaps = [TOOLS[t] for t in remaining(case)]
    region = SCENARIOS[case["scenario"]]["region"]
    clock = None
    if sev == "SEV1":
        name, hours = CLOCKS[region]
        clock = {"what": name, "hours": hours, "from": SCENARIOS[case["scenario"]]["detected"]}
    return {"severity": sev, "severity_reason": why, "root_cause": cause, "root_cause_text": CAUSES.get(cause, "Not yet established"),
            "confidence": confidence, "not_checked": gaps, "clock": clock, "region": region,
            "injections": [e["id"] for e in case["evidence"] if e["injection"]],
            "chain_broken_at": verify_chain(case["evidence"])}


def timeline(case: dict) -> list[dict]:
    rows = [{"time": e["time"], "ref": e["id"], "text": e["text"], "kind": "untrusted text" if e["injection"] else e["tool"]} for e in case["evidence"]]
    sc = SCENARIOS[case["scenario"]]
    rows.append({"time": sc["detected"], "ref": "ALERT", "text": sc["alert"], "kind": "detection"})
    return sorted(rows, key=lambda r: (r["time"], r["ref"] != "ALERT"))


def proposals(case: dict) -> list[dict]:
    """Containment the evidence supports. The agent proposes; it can never execute."""
    if not case["evidence"] or assess(case)["severity"] in ("SEV4", "SEV3"):
        return []
    refs = [e["id"] for e in case["evidence"] if e["signal"] not in ("injection", "approved_change", "expected_activity")]
    return [{"action": a, **ACTIONS[a], "evidence": refs, "state": case["actions"].get(a, "proposed")} for a in SCENARIOS[case["scenario"]]["containment"]]


def decide(case: dict, action: str, role: str, approve: bool) -> dict:
    if action not in {p["action"] for p in proposals(case)}:
        return {"ok": False, "reason": "the evidence does not support that action"}
    if role not in ACTIONS[action]["roles"]:
        audit(case, role, f"refused: {role} may not decide {action}")
        return {"ok": False, "reason": f"{role.replace('_', ' ')} may not approve this; needs {' or '.join(r.replace('_', ' ') for r in ACTIONS[action]['roles'])}"}
    if case["actions"].get(action) in ("approved (simulated)", "rejected"):
        return {"ok": False, "reason": "already decided"}
    case["actions"][action] = "approved (simulated)" if approve else "rejected"
    audit(case, role, f"{'approved' if approve else 'rejected'} {action}")
    return {"ok": True, "state": case["actions"][action]}


def board(history: list[dict] = HISTORY) -> dict:
    def row(items):
        total = sum(i["actions"] for i in items)
        return {"incidents": len(items), "serious": sum(i["severity"] in ("SEV1", "SEV2") for i in items),
                "median_detect": median(i["detect"] for i in items), "median_contain": median(i["contain"] for i in items),
                "median_recover": median(i["recover"] for i in items),
                "actions_closed_pct": round(100 * sum(i["closed"] for i in items) / total),
                "exercised_pct": round(100 * sum(i["exercised"] for i in items) / len(items))}

    regions = {r: row([i for i in history if i["region"] == r]) for r in ("US", "UK", "EU")}
    causes = {}
    for i in history:
        causes[i["cause"]] = causes.get(i["cause"], 0) + 1
    worst = max(regions, key=lambda r: regions[r]["median_contain"])
    top = max(causes, key=causes.get)
    return {"all": row(history), "regions": regions, "causes": dict(sorted(causes.items(), key=lambda kv: -kv[1])),
            "worst_region": worst, "top_cause": top,
            "priorities": [f"{worst}: median time to contain is {regions[worst]['median_contain']:g} minutes and only {regions[worst]['actions_closed_pct']}% of corrective actions are closed. Run a tabletop and add a local commander on call.",
                           f"{top.replace('_', ' ').capitalize()} caused {causes[top]} of {len(history)} incidents. Fund the move to short-lived credentials."]}
