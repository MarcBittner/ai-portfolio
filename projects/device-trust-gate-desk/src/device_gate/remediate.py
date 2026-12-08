"""Tickets from verified findings: MDM-specific action, SLA, control id, and a model-written
user note that code validates before it is shown."""
from __future__ import annotations

import re

from device_gate import llm
from device_gate.data import APPS, MIN_OS, USERS

ACTIONS = {
    ("os", "Jamf"): "Jamf Pro: managed software update to macOS {min} or later (declarative enforcement, deadline {sla}d)",
    ("os", "Intune"): "Intune: assign the feature-update ring for Windows build {min} and expedite",
    ("patch", "Jamf"): "Jamf Pro: run policy 'Install pending updates' on the device",
    ("patch", "Intune"): "Intune: expedited quality-update profile for the device group",
    ("encryption", "Jamf"): "Jamf Pro: push the FileVault configuration profile and escrow the recovery key",
    ("encryption", "Intune"): "Intune: endpoint-security disk encryption policy (BitLocker), escrow key to Entra",
    ("edr", "Jamf"): "Jamf Pro: re-deploy the EDR sensor package and approve its system extension",
    ("edr", "Intune"): "Intune: assign the EDR sensor Win32 app as required",
    ("checkin", "Jamf"): "Jamf Pro: send an MDM push; if still silent after 7 days, disable the device in Okta",
    ("checkin", "Intune"): "Intune: sync the device; if still silent after 7 days, retire it from Okta device assurance",
    ("managed", "Jamf"): "Enroll in Jamf with Okta Device Access; until then only Tier 3 apps are reachable",
    ("managed", "Intune"): "Enroll through Autopilot or Company Portal; until then no app is reachable",
}
CONTROL = {"managed": "ITGC-AC-04", "encryption": "ITGC-DP-02", "edr": "ITGC-SEC-07",
           "os": "ITGC-CM-03", "patch": "ITGC-CM-03", "checkin": "ITGC-AC-04"}
WORDS = {"managed": ("enrol",), "encryption": ("encrypt", "filevault", "bitlocker"),
         "edr": ("edr", "sensor", "antivirus"), "os": ("operating system", "os version"),
         "patch": ("patch", "update"), "checkin": ("check-in", "check in", "sync")}
LABEL = {"managed": "MDM enrolment", "encryption": "disk encryption", "edr": "EDR sensor",
         "os": "OS version", "patch": "patching", "checkin": "MDM check-in"}


def priority(t: dict, device: dict, findings: list[dict]) -> tuple[str, int]:
    tier1 = any(APPS[a]["tier"] == 1 for a in USERS[device["owner"]]["apps"])
    hard = any(f["status"] == "hard" for f in findings)
    if tier1 and hard:
        return "P1", 3
    return ("P2", 7) if hard or tier1 else ("P3", 14)


def build_ticket(t: dict, device: dict, findings: list[dict], n: int) -> dict:
    prio, sla = priority(t, device, findings)
    min_os = ".".join(map(str, MIN_OS[device["platform"]]))
    items = [{"check": f["check"], "status": f["status"], "why": f["why"],
              "action": ACTIONS[(f["check"], device["mdm"])].format(min=min_os, sla=sla),
              "control": CONTROL[f["check"]]} for f in findings]
    sox = any(APPS[a]["sox"] for a in USERS[device["owner"]]["apps"])
    return {"id": f"T-{n:03d}", "device": device["id"], "owner": device["owner"], "mdm": device["mdm"],
            "priority": prio, "sla_days": sla, "sox": sox, "items": items, "state": "open", "note": None}


def template_note(ticket: dict) -> str:
    names = ", ".join(LABEL[i["check"]] for i in ticket["items"])
    return (f"Your laptop needs a quick fix to keep your access working: {names}. "
            f"IT will handle it remotely; please keep the laptop online and restart when asked.")


def validate_note(text: str, ticket: dict) -> str | None:
    """Return a rejection reason or None. The note may only talk about checks that failed and
    may not carry numbers or links that code did not put there."""
    low = text.lower()
    failing = {i["check"] for i in ticket["items"]}
    for c, words in WORDS.items():
        if c not in failing and any(w in low for w in words):
            return f"mentions {LABEL[c]}, which did not fail"
    if re.search(r"https?://|www\.", low):
        return "contains a link"
    if re.search(r"\d", text):
        return "contains a number"
    if len(text) < 20:
        return "too short"
    return None


def draft_note(ticket: dict, visitor: str = "") -> dict:
    fallback = template_note(ticket)
    names = ", ".join(LABEL[i["check"]] for i in ticket["items"])
    out = llm.chat(
        "You write short, friendly IT notices to employees. Two sentences, no lists, no numbers, "
        "no links, no greeting, no sign-off.",
        f"The employee's laptop failed these device checks: {names}. Tell them IT will fix it "
        "remotely and what to do meanwhile (keep it online, restart if asked).",
        fallback, visitor, max_tokens=90)
    if out["tier"] != "offline":
        bad = validate_note(out["text"], ticket)
        if bad:
            return {"text": fallback, "tier": "offline",
                    "label": f"deterministic template (model reply rejected: {bad})"}
    return out
