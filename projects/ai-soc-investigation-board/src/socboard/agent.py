"""The investigation agent: fixed tool calls over the alert's evidence, a weighted score, and a confidence the human-review gate reads."""

from __future__ import annotations

WEIGHTS = {
    "impossible_travel": 3, "mfa_fatigue": 3, "new_device": 1, "proc_suspicious": 3, "encoded_cmd": 2, "port_sweep": 2,
    "exfil_dest_unapproved": 3, "off_hours": 1,
    "known_scanner": -3, "change_ticket": -3, "approved_dest": -2, "known_device": -2, "mfa_ok": -1,
}
TOOLS = [
    ("asset_lookup", "Which asset and how critical", ("asset_crit", "known_device", "new_device")),
    ("auth_log_query", "Sign-in history, MFA prompts and travel", ("impossible_travel", "mfa_fatigue", "mfa_ok")),
    ("process_tree", "Parent and child processes, command line", ("proc_suspicious", "encoded_cmd")),
    ("network_flow_query", "Destinations, volume and scanning", ("port_sweep", "exfil_dest_unapproved", "approved_dest", "known_scanner")),
    ("threat_intel_lookup", "Indicator reputation", ("ti_score",)),
    ("change_calendar", "Approved change tickets and hours", ("change_ticket", "off_hours")),
]
MALICIOUS_AT = 1.5
SPAN = 3.5


def investigate(alert: dict) -> dict:
    sig = alert["signals"]
    steps, score, reasons = [], 0.0, []
    for name, purpose, keys in TOOLS:
        found = {k: sig[k] for k in keys if k in sig}
        steps.append({"tool": name, "purpose": purpose, "found": found or "nothing notable"})
        for k, v in found.items():
            if k == "ti_score":
                pts = v / 25
            elif k == "mfa_fatigue":
                pts = WEIGHTS[k] if v >= 5 else 0
            elif k in WEIGHTS and v:
                pts = WEIGHTS[k]
            else:
                continue
            if pts:
                score += pts
                reasons.append({"signal": k, "points": round(pts, 2)})
    if sig.get("asset_crit", 0) >= 3 and score > 0:
        score += 1
        reasons.append({"signal": "critical asset", "points": 1})
    verdict = "malicious" if score >= MALICIOUS_AT else "benign"
    confidence = round(min(1.0, abs(score - MALICIOUS_AT) / SPAN), 2)
    return {"alert_id": alert["id"], "steps": steps, "score": round(score, 2), "reasons": reasons, "verdict": verdict, "confidence": confidence}


def decide(result: dict, threshold: float) -> str:
    return "auto" if result["confidence"] >= threshold else "human_review"
