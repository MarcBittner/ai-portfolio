"""Mutating actions are proposed by code, run only after a named approver decides, and every decision is hash-chained into an audit log."""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

from . import tools
from .telemetry import Scenario

MAX_SESSIONS = 300
MAX_AUDIT = 200


class ApprovalError(ValueError):
    pass


def propose(s: Scenario, root_cause: str | None) -> list[dict]:
    if root_cause is None or root_cause == "false_alarm":
        return []
    p99 = tools.metric(s, "p99_ms")
    base = p99["baseline"]
    dep = [d for d in tools.deploys(s)["deploys"] if d["service"] == "matching-engine"]
    table = {
        "bad_deploy": ("rollback", f"matching-engine {dep[0]['version'] if dep else 'latest'}", "Roll back to the previous version", "medium", True, f"p99 expected back near {base:g} ms"),
        "saturation": ("scale_out", "ws-edge and matching-engine", "Scale replicas from 12 to 20 and shed non-essential market data", "low", True, "connection use expected under 70%"),
        "dependency_failure": ("failover", "settlement-gateway route", "Open the circuit breaker and fail over to the secondary settlement route", "medium", True, "gateway errors expected under 1%"),
        "config_drift": ("terraform_apply", "kubernetes_horizontal_pod_autoscaler_v2.matching_engine", "Re-apply Terraform to restore max_replicas 24 and min_replicas 12", "medium", True, "replicas expected to follow demand again"),
        "noisy_alert": ("alert_change", s.alert["name"], "Replace the static threshold with a multi-window burn-rate alert on the latency SLO", "low", True, "alert would not have fired on this day's spikes"),
    }
    kind, target, desc, risk, reversible, expected = table[root_cause]
    return [{"id": f"{s.id}:{kind}", "kind": kind, "target": target, "description": desc, "risk": risk, "reversible": reversible, "expected": expected, "requires_approval": True}]


class Ledger:
    def __init__(self) -> None:
        self.sessions: OrderedDict[str, dict] = OrderedDict()

    def _s(self, sid: str) -> dict:
        if sid not in self.sessions:
            self.sessions[sid] = {"decisions": {}, "audit": []}
            while len(self.sessions) > MAX_SESSIONS:
                self.sessions.popitem(last=False)
        self.sessions.move_to_end(sid)
        return self.sessions[sid]

    def status(self, sid: str, action_id: str) -> str:
        return self._s(sid)["decisions"].get(action_id, "proposed")

    def decide(self, sid: str, action: dict, decision: str, approver: str) -> dict:
        if decision not in ("approve", "reject"):
            raise ApprovalError("decision must be approve or reject")
        approver = approver.strip()
        if len(approver) < 2:
            raise ApprovalError("a named approver is required")
        st = self._s(sid)
        if action["id"] in st["decisions"]:
            raise ApprovalError("already decided")
        status = "executed (simulated)" if decision == "approve" else "rejected"
        st["decisions"][action["id"]] = status
        prev = st["audit"][-1]["hash"] if st["audit"] else "0" * 16
        entry = {"seq": len(st["audit"]) + 1, "action": action["id"], "kind": action["kind"], "target": action["target"], "decision": decision, "approver": approver, "result": status, "prev": prev}
        entry["hash"] = hashlib.sha256((prev + json.dumps({k: v for k, v in entry.items() if k != "prev"}, sort_keys=True)).encode()).hexdigest()[:16]
        st["audit"] = (st["audit"] + [entry])[-MAX_AUDIT:]
        return entry

    def audit(self, sid: str) -> list[dict]:
        return list(self._s(sid)["audit"])
