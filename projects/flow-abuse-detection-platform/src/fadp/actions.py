"""Approval gate: propose -> approve -> simulated execution, every step in a hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

MAX_SESSIONS = 300
_STORE: OrderedDict[str, dict] = OrderedDict()


class NotApproved(Exception):
    pass


class UnknownAction(Exception):
    pass


class Refused(Exception):
    pass


def _session(sid: str) -> dict:
    s = _STORE.get(sid)
    if s is None:
        s = _STORE[sid] = {"actions": {}, "audit": []}
        while len(_STORE) > MAX_SESSIONS:
            _STORE.popitem(last=False)
    _STORE.move_to_end(sid)
    return s


def _log(s: dict, aid: str, event: str, by: str) -> None:
    prev = s["audit"][-1]["hash"] if s["audit"] else "0" * 64
    body = {"seq": len(s["audit"]) + 1, "action": aid, "event": event, "by": by, "prev": prev}
    body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    s["audit"].append(body)


def verify_chain(audit: list[dict]) -> bool:
    prev = "0" * 64
    for e in audit:
        body = {k: e[k] for k in ("seq", "action", "event", "by", "prev")}
        if e["prev"] != prev or e["hash"] != hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest():
            return False
        prev = e["hash"]
    return True


def propose(sid: str, rec: dict, action_id: str) -> dict:
    act = next((a for a in rec["actions"] if a["id"] == action_id), None)
    if act is None:
        raise UnknownAction(action_id)
    s = _session(sid)
    cur = s["actions"].get(action_id)
    if cur:
        return cur
    if act.get("refused"):
        _log(s, action_id, "refused by guard: " + act["refused"], "guard")
        raise Refused(act["refused"])
    cur = {**act, "status": "proposed", "result": None}
    s["actions"][action_id] = cur
    _log(s, action_id, "proposed", "agent")
    if act.get("approval") == "policy-auto":
        return decide(sid, action_id, True, by="policy:auto")
    return cur


def execute(sid: str, action_id: str) -> dict:
    s = _session(sid)
    cur = s["actions"].get(action_id)
    if cur is None:
        raise UnknownAction(action_id)
    if cur["status"] != "approved":
        _log(s, action_id, "execute refused: not approved", "gate")
        raise NotApproved(action_id)
    cur["status"] = "executed (simulated)"
    cur["result"] = f"Simulated: {cur['title']}. No router was touched."
    _log(s, action_id, "executed (simulated)", "gate")
    return cur


def decide(sid: str, action_id: str, approve: bool, by: str = "operator") -> dict:
    s = _session(sid)
    cur = s["actions"].get(action_id)
    if cur is None:
        raise UnknownAction(action_id)
    if cur["status"] != "proposed":
        return cur
    cur["status"] = "approved" if approve else "rejected"
    _log(s, action_id, cur["status"], by)
    return execute(sid, action_id) if approve else cur


def state(sid: str) -> dict:
    s = _session(sid)
    return {"actions": s["actions"], "audit": s["audit"], "chain_ok": verify_chain(s["audit"])}
