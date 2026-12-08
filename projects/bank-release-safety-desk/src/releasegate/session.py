from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

from . import rollout, rules
from .intake import extract

MAX_SESSIONS = 200
MAX_CALLS = 30
DEFAULT_USED_MIN = 9.0
DAY_NAMES = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}


class SessionError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


def window_text(spec: dict) -> str:
    day = DAY_NAMES.get(spec["day"] or "", "in the next window")
    if spec["hour"] is None:
        return day
    return f"{day} at {spec['hour']:02d}:00 Pacific"


class Session:
    def __init__(self, text: str, source: str, budget_used: float = DEFAULT_USED_MIN):
        self.text, self.source = text, source
        self.spec, self.evidence = extract(text)
        self.ctx = {"budget_used": budget_used}
        self.status = "drafted"
        self.approver = ""
        self.release: dict | None = None
        self.audit: list[dict] = []
        self.calls = 0
        self._log("system", "draft", self.spec["service"], f"read from {source}")

    def _log(self, actor: str, action: str, target: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"seq": len(self.audit) + 1, "actor": actor, "action": action, "target": target, "detail": detail, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.audit.append(entry)

    def findings(self) -> list[dict]:
        return rules.evaluate(self.spec, self.ctx)

    def blocking(self) -> list[dict]:
        return [f for f in self.findings() if f["severity"] == "block"]

    def set_budget(self, used: float) -> None:
        if self.status in ("approved", "released"):
            raise SessionError("the change is frozen once approved")
        self.ctx["budget_used"] = used
        self._log("requester", "budget", self.spec["service"], f"error budget used set to {used} min")

    def fix(self, rule_id: str | None, actor: str = "requester") -> None:
        if self.status in ("approved", "released"):
            raise SessionError("the change is frozen once approved")
        fixable = [f["rule_id"] for f in self.findings() if f["fixable"]]
        if rule_id is not None:
            if rule_id not in [f["rule_id"] for f in self.findings()]:
                raise SessionError("that finding is not open", 404)
            if rule_id not in fixable:
                raise SessionError("that finding has no default fix", 422)
            fixable = [rule_id]
        for rid in fixable:
            self.spec = rules.apply_fix(self.spec, rid)
            self._log(actor, "fix", rid, rules.RULES[rid].fix_text)

    def plan(self) -> dict:
        return rollout.plan(self.spec, self.findings(), self.ctx)

    def approve(self, approver: str) -> None:
        approver = approver.strip()
        if not approver:
            raise SessionError("approver name required", 422)
        if self.status == "released":
            raise SessionError("already released")
        open_ = self.blocking()
        if open_:
            raise SessionError(f"{len(open_)} blocking finding(s) still open: " + ", ".join(f["rule_id"] for f in open_))
        self.status, self.approver = "approved", approver
        self._log(approver, "approve", self.spec["service"], f"risk {self.plan()['risk']['level']}")

    def do_release(self) -> dict:
        if self.status != "approved":
            raise SessionError("approve the change before releasing")
        sim = rollout.simulate(self.spec, self.plan(), self.ctx)
        self.release = sim
        self.status = "released"
        outcome = f"auto-rolled back at {sim['tripped']}" if sim["rolled_back"] else "completed all rings"
        self._log("release-bot", "release", self.spec["service"], f"simulated: {outcome}; no deploy is made")
        return sim

    def record(self) -> dict:
        pl = self.plan()
        return {
            "change": {"service": self.spec["service"], "version": self.spec["version"], "window": window_text(self.spec), "source": self.source},
            "controls": {
                "CC8.1 change authorized": {"approver": self.approver or None, "approved": self.status in ("approved", "released")},
                "CC8.1 tested before release": {"rollback": self.spec["rollback"], "rehearsal_rows": self.spec["test_rows"], "load_tested": self.spec["load_tested"]},
                "CC7.2 monitored in rollout": {"rings": [r["share"] for r in pl["rings"]], "triggers": pl["triggers"]},
                "A1.2 availability budget": pl["budget"],
            },
            "risk": pl["risk"], "open_findings": [f["rule_id"] for f in self.findings()],
            "release": self.release, "audit_head": self.audit[-1]["hash"], "audit_entries": len(self.audit),
        }

    def snapshot(self) -> dict:
        found = self.findings()
        return {"source": self.source, "status": self.status, "approver": self.approver, "request": self.text,
                "spec": self.spec, "evidence": self.evidence, "findings": found,
                "blocking": sum(f["severity"] == "block" for f in found),
                "plan": self.plan(), "window": window_text(self.spec), "budget_used": self.ctx["budget_used"],
                "release": self.release, "audit": self.audit}


class Store:
    def __init__(self):
        self._items: OrderedDict[str, Session] = OrderedDict()

    def put(self, sid: str, s: Session) -> None:
        self._items[sid] = s
        self._items.move_to_end(sid)
        while len(self._items) > MAX_SESSIONS:
            self._items.popitem(last=False)

    def get(self, sid: str) -> Session:
        if sid not in self._items:
            raise SessionError("no analysis yet: load a change request first", 404)
        self._items.move_to_end(sid)
        return self._items[sid]
