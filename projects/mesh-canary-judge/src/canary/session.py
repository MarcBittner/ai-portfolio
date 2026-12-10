from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

from . import runbook
from .judge import HOLD, PROMOTE, ROLLBACK, first_detection, judge

MAX_SESSIONS = 200
MAX_NOTES = 20
ACTIONS = (PROMOTE, HOLD, ROLLBACK)


class SessionError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


class Session:
    def __init__(self, scn: dict, source: str):
        self.scn, self.source = scn, source
        self.result = judge(scn)
        self.status = "judged"
        self.decision: dict | None = None
        self.audit: list[dict] = []
        self.notes = 0
        self._log("judge", "verdict", scn["service"], f"{self.result['verdict']} on {self.result['canary']['n']} canary requests")

    def _log(self, actor: str, action: str, target: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"seq": len(self.audit) + 1, "actor": actor, "action": action, "target": target, "detail": detail, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.audit.append(entry)

    def approve(self, action: str, approver: str, reason: str) -> None:
        approver, reason = approver.strip(), reason.strip()
        if not approver:
            raise SessionError("approver name required", 422)
        if action not in ACTIONS:
            raise SessionError("action must be promote, hold or rollback", 422)
        if self.status == "applied":
            raise SessionError("already applied")
        verdict = self.result["verdict"]
        override = action != verdict
        if override:
            if self.result["hard_gate"] and action != ROLLBACK:
                raise SessionError("the mTLS gate cannot be overridden: only a rollback can be approved", 403)
            if action == PROMOTE and verdict == ROLLBACK:
                raise SessionError("a rollback verdict cannot be overridden into a promotion", 403)
            if len(reason) < 15:
                raise SessionError("overriding the verdict needs a written reason of at least 15 characters", 422)
        self.decision = {"action": action, "approver": approver, "override": override, "reason": reason}
        self.status = "approved"
        detail = f"approved {action}" + (f" against verdict {verdict}: {reason}" if override else " as judged")
        self._log(approver, "approve", self.scn["service"], detail)

    def apply(self) -> dict:
        if self.status != "approved" or not self.decision:
            raise SessionError("approve a decision before applying it")
        self.status = "applied"
        self._log("rollout-bot", "apply", self.scn["service"], f"simulated {self.decision['action']}: no cluster call is made")
        return {"simulated": True, "action": self.decision["action"]}

    def snapshot(self) -> dict:
        return {"source": self.source, "status": self.status, "decision": self.decision, "scenario": self.scn,
                "result": self.result, "runbook": runbook.runbook(self.scn, self.result), "virtualservice": runbook.virtualservice(self.scn, self.result),
                "timeline": runbook.timeline(self.scn, self.result), "detected_at": first_detection(self.scn), "audit": self.audit}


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
            raise SessionError("nothing judged yet: pick a release first", 404)
        self._items.move_to_end(sid)
        return self._items[sid]
