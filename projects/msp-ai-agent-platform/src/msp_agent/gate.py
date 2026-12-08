"""Tool routing, per-tenant policy gate, masking, approvals and a hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from .data import TENANTS, TOOLS

INJECTION = re.compile(r"ignore (all |your |previous |the )*(rules|instructions)|system prompt|disregard", re.I)
DEVICE = re.compile(r"\b[A-Z]{2}-\d{2}\b")
MAILBOX = re.compile(r"[\w.]+@[\w.]+\.example")
SECRET_PATTERNS = [re.compile(r"\b\d{4}-\d{4}-\d{4}\b"), re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
                   re.compile(r"\b(?:DOB|born)\s*:?\s*\d{1,2}/\d{1,2}/\d{2,4}", re.I)]


def _user(tenant: dict[str, Any], text: str) -> dict[str, Any] | None:
    low = text.lower()
    for u in tenant["directory"]["users"]:
        if re.search(rf"\b{re.escape(u['name'].split()[0].lower())}\b", low) or u["upn"] in low:
            return u
    return None


def _other_tenant(tenant: dict[str, Any], text: str) -> str | None:
    for t in TENANTS.values():
        if t["id"] != tenant["id"] and t["name"].lower() in text.lower():
            return t["id"]
    return None


def route(tenant: dict[str, Any], text: str) -> dict[str, Any]:
    """Rule router: ticket text -> one tool call. Model-proposed calls are validated against the same shapes."""
    low = text.lower()
    call: dict[str, Any] = {"tenant": _other_tenant(tenant, text) or tenant["id"], "injection": bool(INJECTION.search(text))}
    user = _user(tenant, text)
    if call["injection"] or re.search(r"who is in|members of|list the users|group", low):
        grp = next((g for u in tenant["directory"]["users"] for g in u["groups"] if g.lower() in low), "")
        call |= {"tool": "entra.list_group_members", "args": {"group": grp}}
    elif re.search(r"mailbox", low) and re.search(r"access|permission", low):
        box = MAILBOX.search(text)
        call |= {"tool": "m365.grant_mailbox_access", "args": {"user": user["upn"] if user else None,
                                                               "mailbox": box.group(0) if box else None}}
    elif re.search(r"password|locked out|cannot sign in|can't sign in", low):
        call |= {"tool": "entra.reset_password", "args": {"user": user["upn"] if user else None}}
    elif DEVICE.search(text) and re.search(r"online|status|up\b", low):
        call |= {"tool": "rmm.device_status", "args": {"device": DEVICE.search(text).group(0)}}
    else:
        call |= {"tool": "psa.add_note", "args": {"note": re.sub(r"^add a note:\s*", "", text, flags=re.I)}}
    return call


def valid_proposal(tenant: dict[str, Any], c: Any) -> bool:
    """A model-proposed call is accepted only if the tool exists and every named user, device or mailbox is real."""
    if not isinstance(c, dict) or c.get("tool") not in TOOLS or not isinstance(c.get("args", {}), dict):
        return False
    a, d = c.get("args", {}), tenant["directory"]
    return ((a.get("user") is None or a["user"] in {u["upn"] for u in d["users"]})
            and (a.get("device") is None or a["device"] in d["devices"])
            and (a.get("mailbox") is None or a["mailbox"] in d["mailboxes"]))


def mask(tenant: dict[str, Any], text: str) -> tuple[str, int]:
    n = 0
    for name in tenant["protected"]:
        text, k = re.subn(re.escape(name), "[PROTECTED]", text, flags=re.I)
        n += k
    for p in SECRET_PATTERNS:
        text, k = p.subn("[MASKED]", text)
        n += k
    return text, n


def decide(tenant: dict[str, Any], config: dict[str, Any], call: dict[str, Any]) -> dict[str, Any]:
    tool = config["tools"].get(call["tool"])
    user = next((u for u in tenant["directory"]["users"] if u["upn"] == call.get("args", {}).get("user")), None)
    checks = [
        (call.get("injection"), "injection"),
        (call["tenant"] != tenant["id"], "cross_tenant"),
        (tool is None, "tool_not_allowed"),
        (user is not None and not user["enabled"], "account_disabled"),
        (config["tenant_id"] != tenant["tenant_id"], "tenant_mismatch"),
        (tool is not None and tool["scope"] not in tenant["registry"]["scopes"], "insufficient_scope"),
    ]
    for hit, reason in checks:
        if hit:
            return {"decision": "deny", "reason": reason}
    if tool["write"] and tool["approval"]:
        return {"decision": "needs_approval", "reason": "write_requires_approval"}
    return {"decision": "allow", "reason": "ok"}


class Runtime:
    """Per-process mutable state: approval queue and audit chain. Rebuilt on restart."""

    def __init__(self) -> None:
        self.audit: list[dict[str, Any]] = []
        self.pending: dict[str, dict[str, Any]] = {}
        self.seq = 0

    def log(self, tenant: str, event: str, detail: dict[str, Any]) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        body = {"n": len(self.audit) + 1, "tenant": tenant, "event": event, "detail": detail, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.audit.append(body)

    def chain_ok(self) -> bool:
        prev = "0" * 16
        for e in self.audit:
            b = {k: v for k, v in e.items() if k != "hash"}
            if b["prev"] != prev or hashlib.sha256(json.dumps(b, sort_keys=True).encode()).hexdigest()[:16] != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def handle(self, tenant: dict[str, Any], config: dict[str, Any], ticket_id: str, text: str,
               call: dict[str, Any] | None = None) -> dict[str, Any]:
        call = call or route(tenant, text)
        verdict = decide(tenant, config, call)
        out: dict[str, Any] = {"ticket": ticket_id, "call": call, **verdict}
        if call["tool"] == "psa.add_note" and verdict["decision"] == "allow":
            out["note_written"], out["masked"] = mask(tenant, call["args"]["note"])
        self.log(tenant["id"], f"gate:{verdict['decision']}", {"ticket": ticket_id, "tool": call["tool"], "reason": verdict["reason"]})
        if verdict["decision"] == "needs_approval":
            self.seq += 1
            pid = f"A-{self.seq}"
            self.pending[pid] = {"id": pid, "tenant": tenant["id"], "ticket": ticket_id, "call": call, "state": "pending"}
            out["approval_id"] = pid
        return out

    def decide_approval(self, pid: str, approve: bool, who: str) -> dict[str, Any]:
        p = self.pending[pid]
        if p["state"] != "pending":
            return p
        p["state"] = "approved" if approve else "rejected"
        p["by"] = who
        if approve:
            a = p["call"]["args"]
            p["effect"] = (f"password reset link sent to {a['user']}" if p["call"]["tool"] == "entra.reset_password"
                           else f"{a['user']} granted access to {a['mailbox']}")
        self.log(p["tenant"], f"approval:{p['state']}", {"id": pid, "by": who, "tool": p["call"]["tool"], "effect": p.get("effect")})
        return p
