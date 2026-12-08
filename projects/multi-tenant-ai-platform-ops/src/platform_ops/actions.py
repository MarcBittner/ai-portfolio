"""Approval gate for mutating actions. Reads are free; anything that changes the world is
proposed, held, decided by a human, executed against a simulator, and logged."""

from __future__ import annotations

import itertools
import threading
import time

MAX_LOG = 500
_lock = threading.Lock()
_ids = itertools.count(1)
_actions: dict[str, dict] = {}
_audit: list[dict] = []


class ActionError(Exception):
    pass


def _log(event: str, a: dict, by: str = "agent") -> None:
    _audit.append({"t": int(time.time()), "event": event, "action": a["id"],
                   "kind": a["kind"], "target": a["target"], "by": by})
    del _audit[:-MAX_LOG]


def propose(recommended: dict | None, scenario: str, seed: int) -> dict:
    if recommended is None:
        raise ActionError("investigation recommends no action")
    with _lock:
        aid = f"act-{next(_ids)}"
        a = {**recommended, "id": aid, "status": "pending_approval", "scenario": scenario,
             "seed": seed, "result": None}
        _actions[aid] = a
        for old in list(_actions)[:-MAX_LOG]:
            del _actions[old]
        _log("proposed", a)
        return dict(a)


def decide(aid: str, approve: bool, by: str = "visitor") -> dict:
    with _lock:
        a = _actions.get(aid)
        if a is None:
            raise ActionError("unknown action")
        if a["status"] != "pending_approval":
            raise ActionError(f"action already {a['status']}")
        if approve:
            a["status"] = "executed_simulated"
            a["result"] = _simulate(a)
            _log("approved+executed(simulated)", a, by)
        else:
            a["status"] = "rejected"
            _log("rejected", a, by)
        return dict(a)


def _simulate(a: dict) -> str:
    return {
        "rollback_deploy": "kong-gateway back on the previous version; route registration healthy in the simulator",
        "scale_node_pool": "pool max raised; pending pods drained in the simulator",
        "failover_replica": "schema writes now go to the healthy replica; stalled workflows resumed",
        "terraform_reconcile": "state reconciled; provisioner role restored through code",
        "tune_alert": "alert now requires ten minutes above threshold",
    }[a["kind"]]


def audit() -> list[dict]:
    with _lock:
        return list(_audit[-50:])


def get(aid: str) -> dict | None:
    with _lock:
        a = _actions.get(aid)
        return dict(a) if a else None
