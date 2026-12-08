"""Mutating actions are proposed, wait for a human decision, and are audited. Nothing here touches a real device."""

from __future__ import annotations

import itertools
import threading
import time

from . import change as ch
from . import triage as tg

MAX_LOG = 200
_lock = threading.Lock()
_ids = itertools.count(1)
PROPOSALS: dict[str, dict] = {}
AUDIT: list[dict] = []


class ActionError(ValueError):
    pass


def _log(pid: str, event: str, who: str, detail: str) -> None:
    AUDIT.append({"at": time.strftime("%H:%M:%S", time.gmtime()) + " UTC", "proposal": pid, "event": event, "by": who, "detail": detail})
    del AUDIT[:-MAX_LOG]


def propose(case_id: str, who: str = "triage-agent") -> dict:
    case = tg.CASES.get(case_id)
    if case is None:
        raise ActionError("unknown case")
    act = tg.investigate(case)
    if act["action"] is None:
        raise ActionError("this case needs no action")
    with _lock:
        pid = f"ACT-{next(_ids)}"
        PROPOSALS[pid] = {"id": pid, "case": case_id, **act["action"], "draft_change": act["draft_change"], "status": "proposed", "decided_by": None, "result": ""}
        _log(pid, "proposed", who, act["action"]["label"])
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
        who = (who or "on-call").strip()[:40]
        if decision == "reject":
            p.update(status="rejected", decided_by=who, result="no action taken")
            _log(pid, "rejected", who, "")
            return dict(p)
        if p["kind"] == "open_change":
            verdict = ch.assess(p["draft_change"])["verdict"]
            if verdict == ch.REJECT:
                _log(pid, "blocked", who, "the change planner rejected the draft change")
                raise ActionError("the change planner rejects this change: it cannot be approved")
            p["result"] = f"change request opened in the queue (simulated); planner verdict {verdict}"
        elif p["kind"] == "rollback_change":
            p["result"] = f"rollback of {p['args']['change']} scheduled through the change pipeline (simulated)"
        else:
            p["result"] = "ticket created (simulated)"
        p.update(status="approved", decided_by=who)
        _log(pid, "approved", who, p["result"])
        return dict(p)
