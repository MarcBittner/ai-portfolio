"""Remediations are proposed, wait for the named approver and are audited. Nothing here touches a cluster."""

from __future__ import annotations

import itertools
import threading
import time

from . import triage as tg

MAX_LOG = 200
APPROVERS = ("platform-oncall", "security-oncall")
_lock = threading.Lock()
_ids = itertools.count(1)
PROPOSALS: dict[str, dict] = {}
AUDIT: list[dict] = []


class ActionError(ValueError):
    pass


def _log(pid: str, event: str, who: str, detail: str) -> None:
    AUDIT.append({"at": time.strftime("%H:%M:%S", time.gmtime()) + " UTC", "proposal": pid, "event": event, "by": who, "detail": detail})
    del AUDIT[:-MAX_LOG]


def propose(case_id: str) -> dict:
    case = tg.CASES.get(case_id)
    if case is None:
        raise ActionError("unknown case")
    act = tg.investigate(case)["action"]
    if act is None:
        raise ActionError("this case needs no action")
    with _lock:
        pid = f"ACT-{next(_ids)}"
        PROPOSALS[pid] = {"id": pid, "case": case_id, "cluster": case["cluster"], **act, "status": "proposed", "decided_by": None, "result": ""}
        _log(pid, "proposed", "diagnosis-agent", act["label"])
        while len(PROPOSALS) > MAX_LOG:
            PROPOSALS.pop(next(iter(PROPOSALS)))
        return dict(PROPOSALS[pid])


def decide(pid: str, decision: str, who: str) -> dict:
    with _lock:
        p = PROPOSALS.get(pid)
        if p is None:
            raise ActionError("unknown proposal")
        if p["status"] != "proposed":
            raise ActionError(f"already {p['status']}")
        if who not in APPROVERS:
            raise ActionError("unknown approver")
        if decision == "reject":
            p.update(status="rejected", decided_by=who, result="no action taken")
            _log(pid, "rejected", who, "")
            return dict(p)
        if who != p["approver"]:
            _log(pid, "blocked", who, f"needs {p['approver']}")
            raise ActionError(f"this change needs {p['approver']}: an identity change is not approved by the platform rota")
        a = p["args"]
        if p["kind"] == "raise_nodegroup_max" and a["to"] > a["cap"]:
            _log(pid, "blocked", who, "above the account capacity cap")
            raise ActionError(f"{a['to']} nodes is above the capacity cap of {a['cap']}")
        p.update(status="approved", decided_by=who, result=f"{p['label']} on {p['cluster']} (simulated dry run, nothing applied)")
        _log(pid, "approved", who, p["result"])
        return dict(p)
