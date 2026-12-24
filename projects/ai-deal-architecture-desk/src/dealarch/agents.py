"""A small MCP tool server (JSON-RPC over HTTP) with per-agent scopes, approval holds and a hash-chained log."""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

AGENTS = {
    "research": {"label": "Research agent", "scopes": ["calls:read", "deals:read"], "region": "EU"},
    "followup": {"label": "Follow-up agent", "scopes": ["calls:read", "deals:read", "email:draft", "email:send"], "region": "EU"},
    "offshore": {"label": "Contractor assistant", "scopes": ["calls:read", "deals:read"], "region": "US"},
}
TOOLS = {
    "search_calls": {"scope": "calls:read", "approval": False, "text": "Search call transcripts for an account", "arg": "account"},
    "get_deal_risks": {"scope": "deals:read", "approval": False, "text": "List the risks on an open deal", "arg": "deal"},
    "draft_followup": {"scope": "email:draft", "approval": False, "text": "Draft a follow-up email, unsent", "arg": "deal"},
    "send_email": {"scope": "email:send", "approval": True, "text": "Send an email to the buyer", "arg": "deal"},
    "update_opportunity": {"scope": "crm:write", "approval": True, "text": "Change an opportunity in the CRM", "arg": "deal"},
}
RESULTS = {
    "search_calls": "2 calls found. 12 Nov: buyer asked where recordings are stored. 3 Dec: security review booked.",
    "get_deal_risks": "No economic buyer on any call. Security review not passed. Close date moved twice.",
    "draft_followup": "Draft ready: 'Thanks for Thursday. Attached are the storage and access answers you asked for.'",
    "send_email": "Email sent (simulated).",
    "update_opportunity": "Opportunity updated (simulated).",
}
GENESIS = "0" * 64
MAX_SESSIONS = 200
MAX_LOG = 100


class Session:
    def __init__(self) -> None:
        self.log: list[dict] = []
        self.pending: dict[str, dict] = {}
        self.count = 0
        self.head = GENESIS

    def record(self, **entry) -> dict:
        self.count += 1
        entry = {"n": self.count, **entry, "prev": self.head}
        entry["hash"] = self.head = _digest(entry)
        self.log.append(entry)
        del self.log[:-MAX_LOG]
        return entry


_sessions: OrderedDict[str, Session] = OrderedDict()


def session(sid: str) -> Session:
    s = _sessions.get(sid)
    if s is None:
        s = _sessions[sid] = Session()
    _sessions.move_to_end(sid)
    while len(_sessions) > MAX_SESSIONS:
        _sessions.popitem(last=False)
    return s


def reset(sid: str) -> None:
    _sessions.pop(sid, None)


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in entry.items() if k != "hash"}, sort_keys=True).encode()).hexdigest()


def verify(log: list[dict]) -> bool:
    for i, e in enumerate(log):
        if e["hash"] != _digest(e) or (i and e["prev"] != log[i - 1]["hash"]):
            return False
    return True


def decide(agent: str, tool: str, eu_only: bool) -> tuple[str, str]:
    a, t = AGENTS.get(agent), TOOLS.get(tool)
    if a is None or t is None:
        return "denied", "unknown agent or tool"
    if eu_only and a["region"] != "EU":
        return "denied", f"data must stay in the EU and this agent runs in {a['region']}"
    if t["scope"] not in a["scopes"]:
        return "denied", f"agent lacks scope {t['scope']}"
    if t["approval"]:
        return "held", "a named person must approve"
    return "allowed", f"scope {t['scope']} granted"


def call(sid: str, agent: str, tool: str, target: str, eu_only: bool = True) -> dict:
    s = session(sid)
    decision, reason = decide(agent, tool, eu_only)
    entry = s.record(agent=agent, tool=tool, target=target, decision=decision, reason=reason)
    if decision == "held":
        s.pending[str(entry["n"])] = {"agent": agent, "tool": tool, "target": target, "eu_only": eu_only}
        while len(s.pending) > 20:
            s.pending.pop(next(iter(s.pending)))
    return {
        "decision": decision,
        "reason": reason,
        "id": str(entry["n"]),
        "result": RESULTS[tool] if decision == "allowed" else None,
    }


def approve(sid: str, hold: str, approver: str, ok: bool) -> dict | None:
    s = session(sid)
    p = s.pending.pop(hold, None)
    if p is None:
        return None
    decision = "approved" if ok else "rejected"
    s.record(agent=p["agent"], tool=p["tool"], target=p["target"], decision=decision, reason=f"by {approver}")
    return {"decision": decision, "result": RESULTS[p["tool"]] if ok else None}


def view(sid: str) -> dict:
    s = session(sid)
    return {
        "log": s.log,
        "pending": [{"id": k, **v} for k, v in s.pending.items()],
        "chain_ok": verify(s.log),
    }


def rpc(sid: str, agent: str, msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if mid is None:
        return None
    if method == "initialize":
        return ok(
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "revenue-tools", "version": "0.1.0"},
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        mine = AGENTS.get(agent, {}).get("scopes", [])
        return ok(
            {
                "tools": [
                    {
                        "name": n,
                        "description": t["text"],
                        "inputSchema": {"type": "object", "properties": {t["arg"]: {"type": "string"}}},
                    }
                    for n, t in TOOLS.items()
                    if t["scope"] in mine
                ]
            }
        )
    if method == "tools/call":
        name = params.get("name")
        if name not in TOOLS:
            return err(-32602, "unknown tool")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        r = call(sid, agent, name, str(args.get(TOOLS[name]["arg"], ""))[:80])
        text = r["result"] if r["decision"] == "allowed" else f"{r['decision']}: {r['reason']}"
        return ok({"content": [{"type": "text", "text": text}], "isError": r["decision"] == "denied"})
    return err(-32601, "method not found")
