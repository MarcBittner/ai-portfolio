"""Policy-as-code decision engine. The decision is a pure function of (policy.json, world, request):
the model never sees it, and the free text of a request is only searched for ticket ids here."""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

from access_broker.world import AGENTS

POLICY = json.loads((Path(__file__).parent / "policy.json").read_text())
TICKET = re.compile(r"\b(?:INC|CASE)-\d{3,6}\b", re.I)


def _match(when: dict, attrs: dict) -> bool:
    return all(attrs.get(k) == v for k, v in when.items())


def decide(req: dict, suspended: frozenset[str] = frozenset(), policy: dict = POLICY) -> dict:
    """req: agent (spiffe id), tool, action, resource, ttl_min (optional), justification (optional)."""
    def out(decision: str, rule: str, reason: str, **kw) -> dict:
        return {"decision": decision, "rule": rule, "reason": reason, **kw}

    agent = AGENTS.get(req["agent"])
    if not agent:
        return out("deny", "N0", "unknown workload identity")
    if req.get("unclear"):
        return out("deny", "N1", req["unclear"])
    res = policy["resources"].get(req["resource"])
    if not res:
        return out("deny", "N1", f"unknown resource {req['resource']}")
    if req["action"] not in ("read", "write"):
        return out("deny", "N2", "action must be read or write")
    attrs = {"action": req["action"], "env": res["env"], "class": res["class"],
             "agent_state": "suspended" if req["agent"] in suspended else "active"}
    for r in policy["rules"]:
        if r["effect"] == "deny" and _match(r["when"], attrs):
            return out("deny", r["id"], r["reason"])
    allowed = any(req["tool"] == t and req["action"] == a and fnmatch.fnmatch(req["resource"], g)
                  for role in agent["roles"] for t, a, g in policy["roles"][role])
    if not allowed:
        return out("deny", "R1", f"the role {', '.join(agent['roles'])} does not grant {req['tool']}:{req['action']} on {req['resource']}")
    cap = policy["ttl_caps_min"][req["action"]]
    ttl = min(int(req.get("ttl_min") or cap), cap)
    extra = {"ttl_min": ttl, "clamped": bool(req.get("ttl_min")) and int(req["ttl_min"]) > cap}
    ticket = None
    for r in policy["rules"]:
        if r["effect"] == "ticket" and _match(r["when"], attrs):
            ids = [t.upper() for t in TICKET.findall(req.get("justification", ""))]
            ok = [t for t in ids if policy["tickets"].get(t, {}).get("open")
                  and req["resource"] in policy["tickets"][t]["resources"]]
            if not ok:
                return out("deny", r["id"], r["reason"] + (f" ({', '.join(ids)} does not qualify)" if ids else ""))
            ticket = ok[0]
    extra["ticket"] = ticket
    for r in policy["rules"]:
        if r["effect"] == "approve" and _match(r["when"], attrs):
            who = [h for h in policy["approvers"].get(agent["team"], []) if h != agent["owner"]] or policy["fallback_approvers"]
            return out("needs_approval", r["id"], r["reason"], approvers=who, **extra)
    return out("allow", "OK", "inside the role, and no rule stands against it", **extra)
