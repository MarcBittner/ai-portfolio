"""One in-memory review session: plan, proposals, approvals, hash-chained audit."""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from .compose import find_duplicates
from .plan import Plan
from .policies import Finding, build_fix, evaluate, generate_test, verify_fix

MAX_SESSIONS = 200
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


class SessionError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class Proposal:
    finding: Finding
    diff: list[str]
    after: dict
    blast: dict
    test_hcl: str
    verified: bool
    status: str = "proposed"
    approver: str = ""

    def public(self) -> dict:
        return {"id": self.finding.id, "status": self.status, "approver": self.approver,
                "finding": self.finding.as_dict(), "diff": self.diff, "blast": self.blast,
                "test_hcl": self.test_hcl, "fix_verified": self.verified}


@dataclass
class Session:
    plan: Plan
    source: str
    proposals: dict[str, Proposal] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    explains: int = 0

    def __post_init__(self):
        self.refresh()

    def refresh(self):
        findings = evaluate(self.plan)
        keep = {p.finding.id: p for p in self.proposals.values() if p.status == "rejected"}
        self.proposals = {}
        for f in findings:
            fix = build_fix(self.plan, f)
            prop = Proposal(f, fix["diff"], fix["after"], fix["blast"],
                            generate_test(f, fix["after"]), verify_fix(self.plan, f, fix["after"]))
            if prop.blast["blocked"]:
                prop.status = "blocked"
            if f.id in keep:
                prop.status = "rejected"
            self.proposals[f.id] = prop

    def log(self, actor: str, action: str, target: str, detail: str) -> dict:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"seq": len(self.audit) + 1, "ts": int(time.time()), "actor": actor,
                 "action": action, "target": target, "detail": detail, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.audit.append(entry)
        return entry

    def get(self, pid: str) -> Proposal:
        prop = self.proposals.get(pid)
        if prop is None:
            raise SessionError(404, "no such proposal")
        return prop

    def approve(self, pid: str, approver: str) -> Proposal:
        prop = self.get(pid)
        approver = approver.strip()
        if not approver or len(approver) > 40:
            raise SessionError(422, "approver name required (1-40 characters)")
        if prop.status == "blocked":
            raise SessionError(409, f"blocked: blast radius {prop.blast['count']} exceeds "
                               f"the limit of {prop.blast['limit']}; split the change first")
        if prop.status != "proposed":
            raise SessionError(409, f"cannot approve a proposal that is {prop.status}")
        prop.status, prop.approver = "approved", approver
        self.log(approver, "approve", pid, f"blast={prop.blast['count']}")
        return prop

    def reject(self, pid: str, actor: str) -> Proposal:
        prop = self.get(pid)
        if prop.status not in ("proposed", "blocked", "approved"):
            raise SessionError(409, f"cannot reject a proposal that is {prop.status}")
        prop.status = "rejected"
        self.log(actor.strip()[:40] or "reviewer", "reject", pid, "")
        return prop

    def apply(self, pid: str) -> dict:
        prop = self.get(pid)
        if prop.status != "approved":
            raise SessionError(409, f"approval required before apply (status: {prop.status})")
        if prop.blast["blocked"]:
            raise SessionError(409, "blocked by blast radius")
        res = self.plan.resources[prop.finding.address]
        res.after = prop.after
        res.actions = ["delete", "create"] if prop.blast["replaced"] else ["update"]
        self.log("simulator", "apply", pid, f"touched={prop.blast['count']} (simulated)")
        before = len(self.proposals)
        self.refresh()
        return {"applied": pid, "findings_before": before, "findings_after": len(self.proposals)}

    def snapshot(self) -> dict:
        props = sorted(self.proposals.values(), key=lambda p: (-p.finding.priority, p.finding.id))
        return {"source": self.source, "resources": self.plan.summary(),
                "proposals": [p.public() for p in props],
                "compose": find_duplicates(self.plan), "audit": self.audit}


class Store:
    def __init__(self):
        self._items: OrderedDict[str, Session] = OrderedDict()

    def put(self, sid: str, session: Session) -> None:
        if not SESSION_ID.match(sid):
            raise SessionError(422, "invalid session id")
        self._items[sid] = session
        self._items.move_to_end(sid)
        while len(self._items) > MAX_SESSIONS:
            self._items.popitem(last=False)

    def get(self, sid: str) -> Session:
        item = self._items.get(sid)
        if item is None:
            raise SessionError(404, "unknown session; press Analyze first")
        return item
