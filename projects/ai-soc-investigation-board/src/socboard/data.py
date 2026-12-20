"""Synthetic alert archetypes. Each carries the evidence the agent's tools can fetch and the ground-truth label used by the evaluation."""

from __future__ import annotations

ARCHETYPES = [
    {"key": "impossible-travel-mfa", "title": "Login from two continents, then an approved MFA push", "label": "malicious",
     "signals": {"impossible_travel": True, "mfa_fatigue": 9, "new_device": True}},
    {"key": "traveling-employee", "title": "Employee logs in from a hotel abroad on a known laptop", "label": "benign",
     "signals": {"impossible_travel": True, "known_device": True, "mfa_ok": True}},
    {"key": "office-macro-shell", "title": "Word spawns an encoded PowerShell that calls a flagged domain", "label": "malicious",
     "signals": {"proc_suspicious": True, "encoded_cmd": True, "ti_score": 90}},
    {"key": "admin-change-window", "title": "Admin runs encoded PowerShell under an approved change ticket", "label": "benign",
     "signals": {"encoded_cmd": True, "change_ticket": True}},
    {"key": "scheduled-vuln-scan", "title": "Port sweep from the vulnerability scanner", "label": "benign",
     "signals": {"port_sweep": True, "known_scanner": True}},
    {"key": "unknown-port-sweep", "title": "Port sweep from an unknown external host", "label": "malicious",
     "signals": {"port_sweep": True, "ti_score": 44}},
    {"key": "off-hours-exfil", "title": "2 GB upload to a personal cloud drive at 03:10", "label": "malicious",
     "signals": {"exfil_dest_unapproved": True, "off_hours": True, "asset_crit": 3}},
    {"key": "backup-upload", "title": "2 GB nightly backup to the approved bucket", "label": "benign",
     "signals": {"approved_dest": True, "off_hours": True}},
    {"key": "new-device-night", "title": "New device signs in at night, nothing else unusual", "label": "malicious",
     "signals": {"new_device": True, "off_hours": True}},
    {"key": "cdn-domain-hit", "title": "Low-confidence threat-intel hit on a CDN domain", "label": "benign",
     "signals": {"ti_score": 30}},
    {"key": "stolen-session-token", "title": "Valid session token replayed from a new network, no other signal", "label": "malicious",
     "signals": {}},
]

VARIANTS = 3


def alerts() -> list[dict]:
    out = []
    for i, arch in enumerate(ARCHETYPES):
        for v in range(VARIANTS):
            sig = dict(arch["signals"])
            if "ti_score" in sig:
                sig["ti_score"] += v * 2
            out.append({"id": f"A-{len(out) + 1:03d}", "archetype": arch["key"], "title": arch["title"], "label": arch["label"], "signals": sig})
    return out


ALERTS = alerts()
BY_ID = {a["id"]: a for a in ALERTS}
