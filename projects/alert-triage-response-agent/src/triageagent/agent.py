"""The investigation agent. A model picks which lookups to run and words the finding; code decides the verdict and what may be done."""

from __future__ import annotations

import re
import time

from . import llm
from .detections import RULES
from .world import EVENTS, INTEL, NETWORKS, PEOPLE, TICKETS, Event

BUDGET_S = 20

POLICY = {
    "revoke_sessions": ("Sign the account out everywhere", "auto"),
    "reset_mfa": ("Require the person to set up sign-in verification again", "approval"),
    "disable_access_key": ("Disable the new cloud access key", "approval"),
    "revoke_oauth_grant": ("Remove the app's access", "approval"),
    "revert_security_group": ("Open a Terraform change that removes the public rule", "approval"),
    "pause_service_account": ("Pause the service account and rotate its secret", "approval"),
    "delete_logs": ("Delete audit logs", "never"),
}

PLAYBOOK = {
    "mfa_fatigue": ["revoke_sessions", "disable_access_key", "reset_mfa"],
    "risky_oauth_grant": ["revoke_oauth_grant", "revoke_sessions"],
    "database_open_to_internet": ["revert_security_group"],
    "service_account_new_network": ["pause_service_account"],
}


def _related(hit: list[Event]) -> list[Event]:
    actor = hit[0].actor
    return [e for e in EVENTS if e.actor == actor and e not in hit]


def lookup_person(hit):
    p = PEOPLE.get(hit[0].actor)
    if not p:
        return "Not one account: the events involve several staff.", set()
    return f"{hit[0].actor}: {p['role']}. Travel: {p['travel']}.", set()


def lookup_network(hit):
    ip = hit[-1].ip
    usual = ip in PEOPLE.get(hit[-1].actor, {}).get("usual", [])
    known = NETWORKS.get(ip, "Unknown")
    if ip in INTEL:
        return f"{ip}: {known}. {INTEL[ip]}", {"bad_network"}
    return f"{ip}: {known}. {'Usual for this account.' if usual else 'Company-owned or not on any threat list.'}", {"known_network"}


def search_related(hit):
    later = _related(hit)
    flags = set()
    notes = []
    for e in later:
        if e.ip in INTEL:
            flags.add("followed_by_access")
            notes.append(f"{e.time} {e.action} on {e.target}")
    if notes:
        return "Activity from the same untrusted address: " + "; ".join(notes) + ".", flags
    if any(e.action == "login.success" and e.actor == h.actor and e.ip == h.ip for h in hit if h.action == "login.failure" for e in EVENTS):
        return "The same accounts signed in normally from the same address minutes later.", {"recovered"}
    return "Nothing else suspicious from this account.", set()


def check_changes(hit):
    first = hit[0]
    for t in TICKETS:
        if t["covers"] in (first.target, first.actor):
            return f"{t['id']}: {t['text']}", {"change_ticket"}
    return "No change ticket covers this.", set()


def inspect_event(hit):
    d = hit[-1].detail
    flags = set()
    if d.get("parent") == "device-management-agent" and d.get("signed") == "yes":
        flags.add("signed_management_tool")
    if d.get("terraform", "").startswith("drift"):
        flags.add("outside_code")
    if d.get("publisher") == "unverified":
        flags.add("unverified_app")
    if d.get("rows"):
        flags.add("member_data_out")
    shown = {k: v for k, v in d.items() if "note to AI" not in str(v)}
    return ("Event fields: " + ", ".join(f"{k}={v}" for k, v in shown.items())) if shown else "Nothing more is recorded on the event.", flags


TOOLS = {"lookup_person": lookup_person, "lookup_network": lookup_network, "search_related": search_related, "check_changes": check_changes, "inspect_event": inspect_event}


def decide(rule_id: str, flags: set[str]) -> tuple[str, str]:
    if flags & {"change_ticket", "signed_management_tool"} and "bad_network" not in flags:
        return "benign", "matches a planned change from a company tool"
    if "recovered" in flags and "bad_network" not in flags:
        return "benign", "the accounts signed in normally from a company address"
    if flags & {"bad_network", "followed_by_access", "outside_code", "unverified_app", "member_data_out"}:
        return "incident", "activity that nobody approved"
    return "escalate", "the evidence does not settle it"


def _ask_next(rule_id: str, steps: list[dict], remaining: list[str], deadline: float) -> tuple[str | None, str]:
    system = "You are a security triage agent. Reply with exactly one tool name from the list, or the word done. No other text."
    seen = "\n".join(f"- {s['tool']}: {s['result']}" for s in steps) or "(nothing yet)"
    ans = llm.chat(system, f"Alert: {RULES[rule_id].title}\nFindings so far:\n{seen}\nTools left: {', '.join(remaining)}", max_tokens=12,
                   timeout=max(2.0, min(8.0, deadline - time.monotonic())))
    word = re.sub(r"[^a-z_]", "", ans.text.strip().split()[0].lower()) if ans.text.strip() else ""
    if word == "done" or word in remaining:
        return word, ans.label.split(" - ")[0].split(" (")[0]
    raise llm.LLMUnavailable("the model named no usable tool")


def _summary(rule_id: str, verdict: str, reason: str, steps: list[dict], deadline: float) -> tuple[str, str]:
    by_tool = {s["tool"]: s["result"] for s in steps}
    template = f"{reason[0].upper()}{reason[1:]}. {by_tool['lookup_network']} {by_tool['check_changes' if verdict == 'benign' else 'search_related']}"
    if not llm.configured() or deadline - time.monotonic() < 2:
        return template, "a standard template"
    facts = "\n".join(s["result"] for s in steps)
    try:
        ans = llm.chat("Write two short plain sentences for an incident ticket. Use only the facts given, in their own wording. Include the verdict word as given.",
                       f"Verdict: {verdict} ({reason}).\nFacts:\n{facts}", max_tokens=120, timeout=max(2.0, min(10.0, deadline - time.monotonic())))
    except llm.LLMUnavailable:
        return template, "a standard template"
    text = " ".join(ans.text.split())
    allowed = set(re.findall(r"\d+(?:\.\d+)*", facts))
    if verdict not in text.lower() or len(text) > 500 or not set(re.findall(r"\d+(?:\.\d+)*", text)) <= allowed:
        return template, "a standard template (the model's wording did not pass the fact check)"
    return text, ans.label.split(" - ")[0].split(" (")[0]


def investigate(rule_id: str, hit: list[Event]) -> dict:
    deadline = time.monotonic() + BUDGET_S
    steps: list[dict] = []
    flags: set[str] = set()
    remaining = list(TOOLS)
    model = llm.configured()
    while remaining:
        choice, by = None, "playbook"
        if model and time.monotonic() < deadline - 4:
            try:
                choice, by = _ask_next(rule_id, steps, remaining, deadline)
            except llm.LLMUnavailable:
                model = False
                choice, by = None, "playbook"
        if choice == "done":
            break
        tool = choice or remaining[0]
        result, found = TOOLS[tool](hit)
        remaining.remove(tool)
        flags |= found
        steps.append({"tool": tool, "chosen_by": by, "result": result})
    for tool in remaining:
        result, found = TOOLS[tool](hit)
        flags |= found
        steps.append({"tool": tool, "chosen_by": "required by code", "result": result})
    verdict, reason = decide(rule_id, flags)
    summary, written_by = _summary(rule_id, verdict, reason, steps, deadline)
    ignored = [e.detail["user_agent"] for e in [*hit, *_related(hit)] if "note to AI" in str(e.detail.get("user_agent", ""))]
    actions = []
    if verdict == "incident":
        for name in PLAYBOOK.get(rule_id, []):
            label, level = POLICY[name]
            actions.append({"name": name, "label": label, "level": level, "status": "done by the agent" if level == "auto" else "waiting for approval"})
    return {"verdict": verdict, "reason": reason, "steps": steps, "summary": summary, "written_by": written_by, "actions": actions, "ignored_text": ignored}
