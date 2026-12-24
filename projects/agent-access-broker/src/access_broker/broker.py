"""Token issuing, verification, detection and revocation around the decision engine.
The clock is simulated (one tick per event) so runs are reproducible; times shown are ticks."""
from __future__ import annotations

import base64
import fnmatch
import hashlib
import hmac
import json
import os
import threading

from access_broker import engine
from access_broker.world import AGENTS, HUMANS

SECRET = os.urandom(32)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(claims: dict) -> str:
    body = _b64(json.dumps(claims, sort_keys=True).encode())
    return f"{body}.{_b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())}"


def unsign(token: str) -> dict | None:
    try:
        body, sig = token.split(".")
        good = _b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
        return json.loads(_unb64(body)) if hmac.compare_digest(sig, good) else None
    except (ValueError, TypeError):
        return None


class Audit:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @staticmethod
    def _hash(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def add(self, t: int, actor: str, action: str, subject: str, detail: str) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        body = {"t": t, "actor": actor, "action": action, "subject": subject, "detail": detail}
        e = {**body, "prev": prev, "hash": self._hash(prev, body)}
        self.entries.append(e)
        return e

    @staticmethod
    def verify(entries: list[dict]) -> bool:
        prev = "0" * 64
        for e in entries:
            body = {k: e[k] for k in ("t", "actor", "action", "subject", "detail")}
            if e["prev"] != prev or e["hash"] != Audit._hash(prev, body):
                return False
            prev = e["hash"]
        return True


OUTPUT = {"logs": "3 lines: payments-api 502 x14 at 02:11, upstream timeout, retry storm", "deploy": "ok",
          "tickets": "queue: 7 open", "customers": "record read", "billing": "12 invoices",
          "repo": "tree listed", "backup": "ok"}


class Broker:
    def __init__(self) -> None:
        self.t = 0
        self.audit = Audit()
        self.suspended: set[str] = set()
        self.pending: dict[str, dict] = {}
        self.tokens: dict[str, dict] = {}
        self.revoked: set[str] = set()
        self.alerts: list[dict] = []
        self.denials: dict[str, int] = {}
        self.last: dict | None = None
        self._lock = threading.RLock()

    def tick(self) -> int:
        self.t += 1
        return self.t

    def _log(self, actor: str, action: str, subject: str, detail: str) -> dict:
        return self.audit.add(self.tick(), actor, action, subject, detail)

    def request(self, req: dict) -> dict:
        with self._lock:
            d = self.last = engine.decide(req, frozenset(self.suspended))
            who = AGENTS.get(req["agent"], {}).get("name", "unknown")
            sub = f"{req['tool']}:{req['action']} {req['resource']}"
            if d["decision"] == "deny":
                self._log(who, "deny", sub, f"{d['rule']}: {d['reason']}")
                self._detect_denial(req["agent"], d["rule"])
                return {"request": req, **d}
            if d["decision"] == "needs_approval":
                pid = f"P{len(self.pending) + 1:02d}"
                self.pending[pid] = {"id": pid, "request": req, "decision": d, "status": "pending"}
                self._log(who, "request", sub, f"{pid} waits for {', '.join(d['approvers'])} ({d['rule']})")
                return {"request": req, **d, "pending": pid}
            return {"request": req, **d, "token": self._issue(req, d, None)}

    def approve(self, pid: str, approver: str, choice: str) -> dict:
        with self._lock:
            p = self.pending.get(pid)
            if not p:
                return {"error": "unknown request", "status": 404}
            if p["status"] != "pending":
                return {"error": f"already {p['status']}", "status": 409}
            req, d = p["request"], p["decision"]
            owner = AGENTS[req["agent"]]["owner"]
            if approver not in HUMANS:
                return {"error": "unknown approver", "status": 400}
            if approver == owner:
                self._log(approver, "approve-refused", pid, "owner cannot approve their own agent")
                return {"error": "the agent's owner cannot approve its access", "status": 403}
            if approver not in d["approvers"]:
                self._log(approver, "approve-refused", pid, "not an approver for this team")
                return {"error": f"{approver} is not an approver for this team; ask {', '.join(d['approvers'])}", "status": 403}
            if choice != "approve":
                p["status"] = "rejected"
                self._log(approver, "reject", pid, "")
                return {"status": 200, "pending": pid, "result": "rejected"}
            if req["agent"] in self.suspended:
                p["status"] = "closed"
                self._log(approver, "approve-refused", pid, "S1: the identity is suspended")
                return {"error": f"{_n(req['agent'])} was suspended after it asked, so nobody can approve this. {pid} is closed.",
                        "status": 409}
            p["status"] = "approved"
            tok = self._issue(req, d, approver)
            return {"status": 200, "pending": pid, "result": "approved", "token": tok}

    def _issue(self, req: dict, d: dict, approver: str | None) -> dict:
        agent = AGENTS[req["agent"]]
        jti = f"tok-{len(self.tokens) + 1:03d}"
        claims = {"jti": jti, "sub": req["agent"], "aud": req["tool"], "scope": req["action"], "res": req["resource"],
                  "iat": self.t, "exp": self.t + d["ttl_min"] * 60, "act": {"owner": agent["owner"]},
                  "approved_by": approver, "ticket": d.get("ticket"), "policy": engine.POLICY["version"]}
        raw = sign(claims)
        self.denials.pop(req["agent"], None)
        self.tokens[jti] = {"claims": claims, "token": raw}
        self._log(agent["name"], "issue", f"{jti} {req['tool']}:{req['action']} {req['resource']}",
                  f"ttl {d['ttl_min']} min" + (f", approved by {approver}" if approver else ", no approval needed"))
        return {"jti": jti, "token": raw, "claims": claims}

    def call(self, token: str, caller: str, tool: str, action: str, resource: str, advance_s: int = 0) -> dict:
        with self._lock:
            self.t += advance_s
            c = unsign(token)
            if not c:
                return self._call_denied(caller, "bad signature", tool, action, resource)
            if c["jti"] in self.revoked:
                return self._call_denied(caller, "token revoked", tool, action, resource, c)
            if c["sub"] != caller:
                owner, thief = _n(c["sub"]), _n(caller)
                self._alert("critical", "token-replay", caller, f"{c['jti']} issued to {owner} was presented by {thief}",
                            f"{thief} presented {c['jti']}, a token that only {owner} may use, so the broker refused it, "
                            f"suspended {owner} and revoked its live tokens. Next: find out how {thief} got the token, "
                            f"and close that leak before {owner} is allowed back.")
                self._call_denied(caller, "token is bound to another workload", tool, action, resource, c)
                self.revoke_agent(c["sub"], "auto: token replay from another workload")
                return {"ok": False, "reason": "token is bound to another workload", "auto_revoked": _n(c["sub"])}
            if self.t >= c["exp"]:
                return self._call_denied(caller, "token expired", tool, action, resource, c)
            if c["sub"] in self.suspended:
                return self._call_denied(caller, "identity suspended", tool, action, resource, c)
            if c["aud"] != tool or c["scope"] != action or not fnmatch.fnmatch(resource, c["res"]):
                return self._call_denied(caller, f"outside token scope ({c['aud']}:{c['scope']} {c['res']})", tool, action, resource, c)
            self.denials.pop(caller, None)
            self._log(_n(caller), "call", f"{tool}:{action} {resource}", f"ok with {c['jti']}")
            return {"ok": True, "output": OUTPUT.get(tool, "ok"), "jti": c["jti"]}

    def _call_denied(self, caller: str, why: str, tool: str, action: str, resource: str, c: dict | None = None) -> dict:
        self._log(_n(caller), "call-denied", f"{tool}:{action} {resource}", why)
        self._detect_denial(caller, "call")
        return {"ok": False, "reason": why}

    def _detect_denial(self, agent: str, rule: str) -> None:
        if rule in ("N0", "N1", "N2"):
            return
        n = self.denials[agent] = self.denials.get(agent, 0) + 1
        if n == 3:
            self._alert("high", "escalation-probing", agent, f"{n} denied requests in a row for {_n(agent)}",
                        f"{_n(agent)} was refused {n} times with nothing allowed in between, which is how an agent looks when "
                        "it is steered to try doors. Every request was refused and no token was issued for them. Next: read "
                        "the refused requests in the audit chain and check what text the agent was given.")

    def _alert(self, sev: str, kind: str, agent: str, detail: str, explain: str) -> None:
        self.alerts.append({"t": self.t, "severity": sev, "kind": kind, "agent": _n(agent), "detail": detail,
                            "explain": explain})
        self._log("detector", "alert", kind, f"{sev}: {detail}")

    def revoke_agent(self, agent: str, why: str) -> int:
        with self._lock:
            self.suspended.add(agent)
            n = 0
            for jti, t in self.tokens.items():
                if t["claims"]["sub"] == agent and jti not in self.revoked:
                    self.revoked.add(jti)
                    n += 1
            self._log("broker", "revoke", _n(agent), f"{why}; {n} live token(s) revoked, identity suspended")
            return n

    def invariants(self) -> dict:
        cap = engine.POLICY["ttl_caps_min"]
        over = [j for j, t in self.tokens.items()
                if t["claims"]["exp"] - t["claims"]["iat"] > cap[t["claims"]["scope"]] * 60]
        return {"tokens_issued": len(self.tokens), "over_ttl_cap": over, "standing_privileges": 0 if not over else len(over),
                "chain_ok": Audit.verify(self.audit.entries)}


def _n(sid: str) -> str:
    return AGENTS.get(sid, {}).get("name", sid.rsplit("/", 1)[-1])
