"""Approval gate: every change is proposed, simulated, approved by a named human, applied to the
sandbox directory and written to a hash-chained audit log. The agent has no write tool."""
from __future__ import annotations

import copy
import hashlib
import json
import threading

from access_gov import kb
from access_gov.directory import Directory


class GateError(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


class Audit:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @staticmethod
    def _hash(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def add(self, actor: str, action: str, subject: str, detail: str) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        body = {"seq": len(self.entries), "actor": actor, "action": action, "subject": subject, "detail": detail}
        entry = {**body, "prev": prev, "hash": self._hash(prev, body)}
        self.entries.append(entry)
        return entry

    def head(self) -> str:
        return self.entries[-1]["hash"] if self.entries else "0" * 64

    @staticmethod
    def verify(entries: list[dict]) -> bool:
        prev = "0" * 64
        for e in entries:
            body = {k: e[k] for k in ("seq", "actor", "action", "subject", "detail")}
            if e["prev"] != prev or e["hash"] != Audit._hash(prev, body):
                return False
            prev = e["hash"]
        return True


class Gate:
    def __init__(self, directory: Directory):
        self.dir = directory
        self.audit = Audit()
        self.proposals: dict[str, dict] = {}
        self._lock = threading.Lock()

    def propose(self, finding: dict, grant: dict) -> dict:
        r = kb.remedy(finding["cls"], grant, finding["ctx"].get("used", []))
        with self._lock:
            pid = f"P{len(self.proposals) + 1:02d}"
            p = {"id": pid, "finding": finding["id"], "grant": grant["id"], "identity": grant["identity"], "app": grant["app"],
                 "status": "pending", "decision": None, **r}
            self.proposals[pid] = p
            self.audit.add("access-agent", "propose", pid, f"{r['text']} for finding {finding['id']}")
        return p

    def simulate(self, pid: str) -> dict:
        p = self._get(pid)
        g = self.dir.grants[p["grant"]]
        ident = self.dir.identities[g["identity"]]
        recent = [e for e in self.dir.events.get(g["id"], []) if e["day"] <= 30]
        if p["action"] == "revoke":
            hit = recent
            after = {"perms": [], "state": "revoked"}
        elif p["action"] == "narrow":
            hit = [e for e in recent if e["action"] not in p["keep"]]
            after = {"perms": p["keep"], "state": "narrowed"}
        else:
            hit, after = [], {"perms": g["perms"], "state": f"expires in {p['days']} days"}
        sim = {"would_deny_30d": len(hit), "of_calls_30d": len(recent),
               "actors": sorted({e["by"] for e in hit}), "after": after,
               "requires_ack": ident["kind"] != "human" and bool(hit)}
        p["simulation"] = sim
        return sim

    def decide(self, pid: str, approver: str, decision: str, reason: str = "", ack: bool = False) -> dict:
        p = self._get(pid)
        if decision not in ("approve", "reject"):
            raise GateError(400, "decision must be approve or reject")
        if p["status"] != "pending":
            raise GateError(409, f"proposal already {p['status']}")
        if approver == p["identity"]:
            raise GateError(403, "nobody approves a change to their own access")
        if decision == "reject":
            p["status"], p["decision"] = "rejected", {"by": approver, "reason": reason}
            self.audit.add(approver, "reject", pid, reason or "kept as is")
            return p
        sim = p.get("simulation") or self.simulate(pid)
        if sim["requires_ack"] and not ack:
            raise GateError(409, f"{sim['would_deny_30d']} calls by a live workload in the last 30 days would be denied: "
                                 f"acknowledge the impact to approve")
        self._apply(p)
        p["status"], p["decision"] = "applied", {"by": approver, "reason": reason, "ack": ack}
        self.audit.add(approver, "approve", pid, reason or p["text"])
        self.audit.add("access-agent", "apply", pid, f"{p['text']}: grant {p['grant']} now {sim['after']['state']}")
        return p

    def _apply(self, p: dict) -> None:
        g = self.dir.grants[p["grant"]]
        if p["action"] == "revoke":
            self.dir.revoked[g["id"]] = copy.deepcopy(g)
        elif p["action"] == "narrow":
            g["perms"] = list(p["keep"])
        else:
            g["expires_in_days"] = p["days"]

    def _get(self, pid: str) -> dict:
        if pid not in self.proposals:
            raise GateError(404, "unknown proposal")
        return self.proposals[pid]
