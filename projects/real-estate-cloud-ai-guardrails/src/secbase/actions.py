"""Changes run only after a named approver decides; a change the blast-radius gate blocks cannot be approved. Every decision is hash-chained."""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

MAX_SESSIONS = 300
MAX_AUDIT = 200


class ApprovalError(ValueError):
    pass


class Ledger:
    def __init__(self) -> None:
        self.sessions: OrderedDict[str, dict] = OrderedDict()

    def _s(self, sid: str) -> dict:
        if sid not in self.sessions:
            self.sessions[sid] = {"decisions": {}, "applied": [], "audit": []}
            while len(self.sessions) > MAX_SESSIONS:
                self.sessions.popitem(last=False)
        self.sessions.move_to_end(sid)
        return self.sessions[sid]

    def status(self, sid: str, finding_id: str) -> dict | None:
        return self._s(sid)["decisions"].get(finding_id)

    def applied(self, sid: str) -> tuple:
        return tuple(self._s(sid)["applied"])

    def decide(self, sid: str, finding_id: str, option: dict, decision: str, approver: str) -> dict:
        if decision not in ("approve", "reject"):
            raise ApprovalError("decision must be approve or reject")
        st = self._s(sid)
        if finding_id in st["decisions"]:
            raise ApprovalError("already decided")
        if decision == "approve" and not option["gate"]["allowed"]:
            raise ApprovalError("blocked by the blast-radius gate: " + "; ".join(option["gate"]["reasons"]))
        approver = approver.strip()
        if len(approver) < 2:
            raise ApprovalError("a named approver is required")
        result = "applied (simulated)" if decision == "approve" else "rejected"
        st["decisions"][finding_id] = {"option": option["id"], "result": result, "approver": approver}
        if decision == "approve":
            st["applied"].append((finding_id, option["id"]))
        prev = st["audit"][-1]["hash"] if st["audit"] else "0" * 16
        entry = {"seq": len(st["audit"]) + 1, "finding": finding_id, "option": option["id"], "plan": option["blast"]["plan"], "decision": decision, "approver": approver, "result": result, "prev": prev}
        entry["hash"] = hashlib.sha256((prev + json.dumps({k: v for k, v in entry.items() if k != "prev"}, sort_keys=True)).encode()).hexdigest()[:16]
        st["audit"] = (st["audit"] + [entry])[-MAX_AUDIT:]
        return entry

    def audit(self, sid: str) -> list[dict]:
        return list(self._s(sid)["audit"])
