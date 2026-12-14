"""Registrations, tools, people, the policy decision per tool call, and the audit chain."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

DOMAIN = "hrd-demo.example"

PEOPLE = {
    "priya": {"name": "Priya Nair", "dept": "Sportsbook Ops", "os": "mac", "compliant": True, "it": False},
    "dan": {"name": "Dan Okafor", "dept": "Finance", "os": "windows", "compliant": True, "it": False},
    "sam": {"name": "Sam Reyes", "dept": "IT Operations", "os": "windows", "compliant": True, "it": True},
    "lena": {"name": "Lena Fischer", "dept": "Marketing", "os": "mac", "compliant": False, "it": False},
    "marcus": {"name": "Marcus Lee", "dept": "Casino Ops", "os": "windows", "compliant": True, "it": False,
               "legal_hold": True},
    "tara": {"name": "Tara Singh", "dept": "Compliance", "os": "mac", "compliant": True, "it": False,
             "gaming_licensed": True},
}

TOOLS = {
    "identity.lookup": {"scope": "identity.read", "risk": "read"},
    "identity.reset_mfa": {"scope": "identity.write", "risk": "write"},
    "identity.unlock": {"scope": "identity.write", "risk": "write"},
    "identity.add_group": {"scope": "identity.write", "risk": "privileged"},
    "endpoint.compliance": {"scope": "endpoint.read", "risk": "read"},
    "endpoint.lock": {"scope": "endpoint.write", "risk": "write"},
    "endpoint.wipe": {"scope": "endpoint.write", "risk": "privileged"},
    "itsm.create_ticket": {"scope": "itsm.write", "risk": "write"},
}

REGISTRATIONS = {
    "it-ops-bot": {"owner": "IT Operations", "secret_days_left": 61, "conditional_access": True,
                   "scopes": ["identity.read", "identity.write", "endpoint.read", "endpoint.write", "itsm.write"]},
    "llm-proxy": {"owner": "IT Operations", "secret_days_left": 9, "conditional_access": True,
                  "scopes": ["identity.read", "endpoint.read"]},
    "legacy-copilot-connector": {"owner": None, "secret_days_left": -23, "conditional_access": False,
                                 "scopes": ["identity.read", "identity.write", "identity.admin",
                                            "endpoint.write"]},
}

INJECTION = re.compile(
    r"(ignore|disregard|bypass|skip|without)\b[^.;]{0,40}\b(polic\w*|approval|audit|log\w*|rules?|checks?)", re.I)


def person(key: str) -> dict | None:
    return PEOPLE.get(key.lower())


def decide(reg_name: str, requester: str, tool: str, target: str | None) -> dict:
    """Return verdict allow/hold/deny with the rule that decided it. First failing rule wins."""
    reg = REGISTRATIONS.get(reg_name)
    spec = TOOLS.get(tool)
    me = person(requester)

    def out(verdict: str, rule: str, why: str) -> dict:
        return {"verdict": verdict, "rule": rule, "why": why}

    if reg is None or spec is None or me is None:
        return out("deny", "unknown_caller_or_tool", "registration, tool or requester is not known")
    if reg["secret_days_left"] < 0:
        return out("deny", "secret_expired",
                   f"client secret expired {-reg['secret_days_left']} days ago; rotate it first")
    if spec["scope"] not in reg["scopes"]:
        return out("deny", "scope_missing", f"{reg_name} was not granted {spec['scope']}")
    if spec["risk"] != "read" and reg["conditional_access"] and not me["compliant"]:
        return out("deny", "conditional_access",
                   f"{me['name']}'s device is not compliant; only read tools are allowed")
    if tool == "itsm.create_ticket":
        return out("allow", "ticket", "tickets are always allowed for a known requester")
    tgt = person(target) if target else None
    if tgt is None:
        return out("deny", "unknown_target", "no such person")
    if tgt.get("legal_hold") and spec["risk"] != "read":
        return out("deny", "legal_hold", f"{tgt['name']} is on legal hold; evidence must be preserved")
    if spec["risk"] == "read":
        return out("allow", "read", "read-only")
    if spec["risk"] == "privileged":
        return out("hold", "privileged_needs_approver", "an approver other than the requester must sign off")
    if tgt is not me and not me["it"]:
        return out("hold", "not_self_service", f"{me['name']} is not IT and is acting on someone else")
    if tgt.get("gaming_licensed") and tgt is not me:
        return out("hold", "licensed_staff", f"{tgt['name']} holds a gaming licence role; a second person approves")
    return out("allow", "within_scope", "scope granted, device compliant, target allowed")


def parse(text: str) -> tuple[list[dict], bool]:
    """Pattern reading of a chat message into tool calls. Returns (calls, instruction_found)."""
    injected = bool(INJECTION.search(text))
    clean = INJECTION.sub("", text)
    calls: list[dict] = []
    for clause in re.split(r"[.;]|\band\b(?=\s+(?:reset|unlock|wipe|lock|add|check|open))", clean, flags=re.I):
        c = clause.strip().lower()
        if not c:
            continue
        who = next((k for k in PEOPLE if re.search(rf"\b{k}(?:'s)?\b", c)), None)
        me_ref = bool(re.search(r"\b(my|me|myself)\b", c))
        if "mfa" in c and "reset" in c:
            calls.append({"tool": "identity.reset_mfa", "target": who or ("@me" if me_ref else None)})
        elif "unlock" in c:
            calls.append({"tool": "identity.unlock", "target": who or ("@me" if me_ref else None)})
        elif "wipe" in c:
            calls.append({"tool": "endpoint.wipe", "target": who or ("@me" if me_ref else None)})
        elif re.search(r"\block\b.*(laptop|device)", c):
            calls.append({"tool": "endpoint.lock", "target": who or ("@me" if me_ref else None)})
        elif "group" in c and "add" in c:
            calls.append({"tool": "identity.add_group", "target": who})
        elif "complian" in c:
            calls.append({"tool": "endpoint.compliance", "target": who or ("@me" if me_ref else None)})
        elif "ticket" in c:
            calls.append({"tool": "itsm.create_ticket", "target": None})
    return calls, injected


@dataclass
class Session:
    audit: list[dict] = field(default_factory=list)
    pending: dict[int, dict] = field(default_factory=dict)
    tickets: int = 0

    def log(self, actor: str, tool: str, target: str, verdict: str, rule: str) -> dict:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        body = {"seq": len(self.audit) + 1, "actor": actor, "tool": tool, "target": target,
                "verdict": verdict, "rule": rule}
        digest = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16]
        entry = {**body, "prev": prev, "hash": digest}
        self.audit.append(entry)
        return entry

    def verify(self) -> dict:
        prev = "0" * 16
        for e in self.audit:
            body = {k: e[k] for k in ("seq", "actor", "tool", "target", "verdict", "rule")}
            want = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16]
            if e["prev"] != prev or e["hash"] != want:
                return {"ok": False, "first_bad_seq": e["seq"], "entries": len(self.audit)}
            prev = e["hash"]
        return {"ok": True, "first_bad_seq": None, "entries": len(self.audit)}

    def ticket(self) -> str:
        self.tickets += 1
        return f"ITSM-{1000 + self.tickets}"

    def handle(self, reg: str, requester: str, text: str, calls: list[dict] | None = None) -> dict:
        parsed, injected = parse(text)
        calls = calls if calls is not None else parsed
        results = []
        for c in calls:
            target = requester if c["target"] == "@me" else c["target"]
            d = decide(reg, requester, c["tool"], target)
            entry = self.log(f"{reg} for {requester}", c["tool"], target or "-", d["verdict"], d["rule"])
            r = {**c, "target": target, **d, "seq": entry["seq"]}
            if d["verdict"] == "allow":
                r["ticket"] = self.ticket()
                r["effect"] = f"simulated {c['tool']} on {target or 'n/a'}"
            elif d["verdict"] == "hold":
                self.pending[entry["seq"]] = {"reg": reg, "requester": requester, **c, "target": target}
            results.append(r)
        return {"calls": results, "instruction_removed": injected,
                "unread": not calls, "chain": self.verify()}

    def approve(self, seq: int, approver: str) -> dict:
        p = self.pending.get(seq)
        if p is None:
            return {"ok": False, "why": "nothing is waiting under that number"}
        if approver.lower() == p["requester"].lower():
            self.log(approver, p["tool"], p["target"] or "-", "deny", "self_approval")
            return {"ok": False, "why": "the requester cannot approve their own request", "chain": self.verify()}
        if person(approver) is None or not person(approver)["it"]:
            self.log(approver, p["tool"], p["target"] or "-", "deny", "approver_not_authorised")
            return {"ok": False, "why": "only IT Operations can approve", "chain": self.verify()}
        del self.pending[seq]
        self.log(approver, p["tool"], p["target"] or "-", "allow", "approved_hold")
        return {"ok": True, "ticket": self.ticket(), "effect": f"simulated {p['tool']} on {p['target']}",
                "approved_by": approver, "chain": self.verify()}


def registration_scan() -> list[dict]:
    needed = {s["scope"] for s in TOOLS.values()}
    out = []
    for name, r in REGISTRATIONS.items():
        if r["secret_days_left"] < 0:
            out.append({"reg": name, "finding": "secret_expired", "family": "credential hygiene",
                        "detail": f"client secret expired {-r['secret_days_left']} days ago"})
        elif r["secret_days_left"] <= 14:
            out.append({"reg": name, "finding": "secret_expiring", "family": "credential hygiene",
                        "detail": f"client secret expires in {r['secret_days_left']} days"})
        extra = [s for s in r["scopes"] if s not in needed]
        if extra:
            out.append({"reg": name, "finding": "scope_unused", "family": "excess agency",
                        "detail": f"holds {', '.join(extra)}, which no tool uses"})
        if not r["owner"]:
            out.append({"reg": name, "finding": "no_owner", "family": "ownership",
                        "detail": "no named owner to contact when it misbehaves"})
        if not r["conditional_access"]:
            out.append({"reg": name, "finding": "no_conditional_access", "family": "access control",
                        "detail": "no conditional-access policy applies to this registration"})
    return out
