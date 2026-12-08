"""One in-memory review session: config text, proposals, approvals, hash-chained audit."""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from . import netfilter as nf
from .checks import Finding, build_fix, evaluate, public, run_intents

MAX_SESSIONS = 200
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


class SessionError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class Proposal:
    finding: Finding
    fix: dict
    status: str = "proposed"
    approver: str = ""

    def public(self) -> dict:
        return {"id": self.finding.id, "status": self.status, "approver": self.approver,
                "finding": self.finding.as_dict(), "diff": self.fix["diff"], "blast": self.fix["blast"],
                "rollback": self.fix["rollback"], "fix_verified": self.fix["verified"]}


@dataclass
class Session:
    text: str
    source: str
    proposals: dict[str, Proposal] = field(default_factory=dict)
    audit: list[dict] = field(default_factory=list)
    explains: int = 0
    cfg: nf.Config = field(init=False)
    results: list[dict] = field(init=False)

    def __post_init__(self):
        self.refresh()

    def refresh(self):
        self.cfg = nf.parse(self.text)
        self.results = run_intents(self.cfg)
        old = self.proposals
        self.proposals = {}
        for f in evaluate(self.cfg, self.results):
            prop = Proposal(f, build_fix(self.text, self.cfg, f, self.results))
            if prop.fix["blast"]["blocked"]:
                prop.status = "blocked"
            prev = old.get(f.id)
            if prev and prev.status in ("rejected", "approved") and prev.fix["edits"] == prop.fix["edits"] \
                    and prop.status == "proposed":
                prop.status, prop.approver = prev.status, prev.approver
            self.proposals[f.id] = prop

    def log(self, actor: str, action: str, target: str, detail: str) -> dict:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"seq": len(self.audit) + 1, "ts": int(time.time()), "actor": actor, "action": action,
                 "target": target, "detail": detail, "prev": prev}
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
            raise SessionError(409, "blocked: " + "; ".join(prop.fix["blast"]["reasons"]))
        if prop.status != "proposed":
            raise SessionError(409, f"cannot approve a proposal that is {prop.status}")
        prop.status, prop.approver = "approved", approver
        self.log(approver, "approve", pid, f"flows_ok_after={prop.fix['blast']['flows_ok_after']}")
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
        if prop.fix["blast"]["blocked"]:
            raise SessionError(409, "blocked by the pre-change simulation")
        before = len(self.proposals)
        self.text = prop.fix["after_text"]
        self.log("simulator", "apply", pid, f"edits={len(prop.fix['edits'])} (simulated, auto-revert armed in the plan)")
        self.refresh()
        return {"applied": pid, "findings_before": before, "findings_after": len(self.proposals)}

    def snapshot(self) -> dict:
        props = sorted(self.proposals.values(), key=lambda p: (-p.finding.priority, p.finding.id))
        return {"source": self.source, "config": self.text.splitlines(), "intents": public(self.results),
                "proposals": [p.public() for p in props], "audit": self.audit, "no_action": not props}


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
