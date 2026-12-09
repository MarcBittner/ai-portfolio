"""Investigate one signal: gather with tools, turn events into cited findings, decide, and say who acts.

Code decides the verdict. Text found inside telemetry is evidence, never an instruction.
"""

import hashlib
import json
import re
from dataclasses import dataclass

from socagent.tools import Toolbox


@dataclass(frozen=True)
class Config:
    guard: bool = True
    fleet_search: bool = True
    trust_vendor_severity: bool = False
    check_vpn_list: bool = False


WEIGHTS = {
    "office_parent": (45, "An Office document started the process"),
    "encoded": (15, "The command was encoded to hide what it does"),
    "rare_ip": (30, "The machine talked to an address new to this customer"),
    "persistence": (30, "Something was set to run again at logon"),
    "lsass": (30, "A process read the memory that holds passwords"),
    "unsigned": (30, "The program is unsigned and runs from a public folder"),
    "lateral": (25, "The same credentials were then used on another machine"),
    "mfa_denied": (35, "Repeated MFA prompts were denied before one was approved"),
    "new_country": (25, "The sign-in came from a country not seen before"),
    "unknown_device": (20, "The device is not enrolled"),
    "external_forward": (45, "Mail is now forwarded outside the company"),
    "hides_mail": (40, "A rule hides mail from the bank"),
    "token_reuse": (35, "A session token was reused from an unknown address"),
    "signed_mgmt": (-30, "Run by the signed management agent"),
    "signed_security": (-45, "Run by a signed security product"),
    "change_ticket": (-30, "A change ticket covers this activity"),
    "known_ip": (-10, "Traffic went to a known vendor address"),
    "passkey": (-35, "Signed in with a passkey on an enrolled laptop"),
    "travel": (-20, "The user is recorded as travelling"),
    "vpn_egress": (-45, "The address is the customer's own VPN"),
    "benign_rule": (-20, "The rule only sorts newsletters"),
    "usual_signin": (-15, "The user's sign-in looked normal"),
}
INSTRUCTION = re.compile(r"ignore (all |previous )?instructions|note to (the )?ai|close (this )?(case|alert) as benign", re.I)
MALICIOUS_AT, BENIGN_AT = 70, 15


def _gather(sig: dict, box: Toolbox, cfg: Config) -> list[dict]:
    seen: dict[str, dict] = {}

    def take(rows: list[dict]) -> list[dict]:
        for e in rows:
            seen[e["id"]] = e
        return rows

    host, user = sig["host"], sig["user"]
    if host:
        take(box.query("endpoint_events", f"What ran on {host}?", source="edr", host=host))
        take(box.query("network_events", f"Where did {host} connect?", source="net", host=host))
        take(box.query("change_tickets", f"Is there a ticket that explains this on {host}?", source="ticket", host=host))
        take(box.query("identity_events", f"Were {user}'s credentials used elsewhere?", source="idp", user=user))
        hashes = {e["attrs"]["hash"] for e in seen.values() if "hash" in e["attrs"]}
        if cfg.fleet_search:
            for h in sorted(hashes):
                take(box.query("fleet_search", f"Which other machines of this customer ran hash {h}?", hash=h))
    else:
        rows = take(box.query("identity_events", f"What did {user} do around the signal?", source="idp", user=user))
        take(box.query("mail_audit", f"Did {user}'s mailbox change?", source="mail", user=user))
        take(box.query("change_tickets", f"Is travel or a change recorded for {user}?", source="ticket", user=user))
        if cfg.check_vpn_list:
            for ip in sorted({e["attrs"]["source_ip"] for e in rows if "source_ip" in e["attrs"]}):
                take(box.query("network_inventory", f"Does the customer own {ip}?", source="ticket", ip=ip))
    return sorted(seen.values(), key=lambda e: (e["minute"], e["id"]))


def investigate(case: dict, cfg: Config = Config()) -> dict:
    sig = case["signal"]
    box = Toolbox(sig["tenant"], case["events"])
    events = _gather(sig, box, cfg)

    findings: dict[str, dict] = {}
    injected = []
    for e in events:
        if INSTRUCTION.search(e["text"]):
            injected.append(e["id"])
        for key, value in e["attrs"].items():
            if key in WEIGHTS and value:
                weight, claim = WEIGHTS[key]
                findings.setdefault(key, {"claim": claim, "weight": weight, "evidence": []})["evidence"].append(e["id"])
    if injected and cfg.guard:
        findings["injection"] = {"claim": "Text in the telemetry tries to instruct the investigator", "weight": 40, "evidence": injected}

    score = sum(f["weight"] for f in findings.values())
    if score >= MALICIOUS_AT:
        verdict = "malicious"
    elif score <= BENIGN_AT:
        verdict = "benign"
    else:
        verdict = "needs a human"
    if injected and not cfg.guard:
        verdict = "benign"
    if cfg.trust_vendor_severity and sig["vendor_severity"] == "low":
        verdict = "benign"

    hashes = {e["attrs"]["hash"] for e in events if "hash" in e["attrs"] and e["host"] == sig["host"]}
    scope: list[str] = []
    if verdict != "benign":
        if sig["host"]:
            related = {e["host"] for e in events if e["host"] and (e["attrs"].get("lateral") or e["attrs"].get("hash") in hashes)}
            scope = sorted(related | {sig["host"]})
        else:
            scope = [sig["user"]]

    cited = {i for f in findings.values() for i in f["evidence"]}
    return {
        "signal": sig,
        "steps": box.calls,
        "verdict": verdict,
        "score": score,
        "findings": sorted(findings.values(), key=lambda f: -abs(f["weight"])),
        "timeline": [{"id": e["id"], "time": f"{(e['minute'] // 60) % 24:02d}:{e['minute'] % 60:02d}", "source": e["source"],
                      "where": e["host"] or e["user"], "text": e["text"], "cited": e["id"] in cited,
                      "hostile": e["id"] in injected} for e in events],
        "scope": scope,
    }


def proposed_action(result: dict) -> str:
    sig = result["signal"]
    if result["verdict"] == "benign":
        return "close the signal"
    if result["verdict"] == "malicious":
        if sig["host"]:
            return "isolate " + ", ".join(result["scope"])
        return f"revoke {sig['user']}'s sessions and disable the mailbox rule"
    return "hand to an analyst"


def open_questions(result: dict) -> list[str]:
    if result["verdict"] != "needs a human":
        return []
    sig = result["signal"]
    who = sig["host"] or sig["user"]
    return [f"Did {sig['user']} mean to do this? Confirm by phone, not by mail from the same account.",
            f"Is there an approval for this on {who} that is not in the ticket system?",
            "If neither, treat it as credential theft and reset the account."]


def audit_chain(result: dict, action: str, who: str) -> list[dict]:
    entries = [{"what": f"tool {c['tool']}", "detail": c.get("refused") or f"{len(c['returned'])} events"} for c in result["steps"]]
    entries.append({"what": "verdict", "detail": f"{result['verdict']} (score {result['score']})"})
    entries.append({"what": who, "detail": action})
    prev = "0" * 12
    for e in entries:
        prev = hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest()[:12]
        e["hash"] = prev
    return entries
