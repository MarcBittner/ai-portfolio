from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

from . import render
from .model import isolated_p99, shared_p99, simulate
from .planner import plan as make_plan

MAX_SESSIONS = 200
MAX_NOTES = 20


class SessionError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


def verify(scn: dict, plan: dict) -> dict:
    view = [{**t, "qps": plan["cuts"].get(t["name"], t["qps"])} for t in scn["tenants"]]
    layout = plan["layout"]
    sim = simulate(view, layout)
    pred = shared_p99(view, layout["workers"]) if layout["mode"] == "shared" else isolated_p99(view, layout["alloc"])
    rows = []
    for t in scn["tenants"]:
        s, p = sim[t["name"]], pred[t["name"]]
        rows.append({"name": t["name"], "predicted_ms": None if p == float("inf") else round(p),
                     "simulated_ms": None if s != s else round(s), "slo_ms": next(r["slo_ms"] for r in plan["rows"] if r["name"] == t["name"])})
    return {"rows": rows, "seed": 7, "note": "240 s of simulated Poisson traffic, 40 s warm-up discarded; the simulator shares no code with the formulas"}


class Session:
    def __init__(self, scn: dict, source: str):
        self.scn, self.source = scn, source
        self.plan = make_plan(scn["tenants"], scn["workers"], scn["budget"])
        self.status = "planned"
        self.decision: dict | None = None
        self.audit: list[dict] = []
        self.notes = 0
        self._log("planner", "plan", "query-pool", f"{self.plan['strategy']}, {self.plan['workers']} workers, misses: {len(self.plan['misses'])}")

    def _log(self, actor: str, action: str, target: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"seq": len(self.audit) + 1, "actor": actor, "action": action, "target": target, "detail": detail, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.audit.append(entry)

    def approve(self, approver: str, reason: str) -> None:
        approver, reason = approver.strip(), reason.strip()
        if not approver:
            raise SessionError("approver name required", 422)
        if self.status == "applied":
            raise SessionError("already applied")
        degraded = self.plan["degraded"]
        if degraded and len(reason) < 15:
            raise SessionError("this plan leaves tenants over target: approving it needs a written reason of at least 15 characters", 422)
        self.decision = {"approver": approver, "degraded": degraded, "reason": reason}
        self.status = "approved"
        self._log(approver, "approve", "query-pool", "approved degraded plan: " + reason if degraded else "approved plan as computed")

    def apply(self) -> dict:
        if self.status != "approved":
            raise SessionError("approve the plan before applying it")
        self.status = "applied"
        self._log("rollout-bot", "apply", "query-pool", "simulated: no cluster or Terraform call is made")
        return {"simulated": True}

    def snapshot(self) -> dict:
        return {"source": self.source, "status": self.status, "decision": self.decision, "scenario": self.scn, "plan": self.plan,
                "manifest": render.manifests(self.scn, self.plan), "terraform": render.terraform(self.scn, self.plan), "audit": self.audit}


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
            raise SessionError("nothing planned yet: pick a scenario first", 404)
        self._items.move_to_end(sid)
        return self._items[sid]
