"""In-memory audit log and proposal state. Resets on restart by design."""

import threading
import time
from collections import deque

_lock = threading.RLock()
AUDIT: deque = deque(maxlen=500)
PROPOSALS: dict[str, dict] = {}
APPLIED: set[str] = set()
COUNTERS = {"analyses": 0, "explains": 0, "model_calls": 0, "model_errors": 0, "verifier_overrides": 0,
            "approvals": 0, "blocked": 0, "applies": 0}
STARTED = time.time()


def audit(kind: str, **fields) -> None:
    with _lock:
        AUDIT.appendleft({"t": time.strftime("%H:%M:%S", time.gmtime()), "kind": kind, **fields})


def register(p: dict) -> dict:
    with _lock:
        return PROPOSALS.setdefault(p["id"], p)


def decide(pid: str, approve: bool) -> tuple[dict | None, str]:
    with _lock:
        p = PROPOSALS.get(pid)
        if not p:
            return None, "unknown proposal"
        if p["status"] != "proposed":
            return None, f"proposal is already {p['status']}"
        if approve and p["blast"]["blocked"]:
            COUNTERS["blocked"] += 1
            p_reason = p["blast"]["reason"]
            audit("blocked", proposal=pid, reason=p_reason)
            return None, "blast radius: " + p_reason
        p["status"] = "approved" if approve else "rejected"
        COUNTERS["approvals"] += approve
    audit("approve" if approve else "reject", proposal=pid, builders=p["blast"]["builders"])
    return p, ""


def apply(pid: str) -> tuple[dict | None, str]:
    with _lock:
        p = PROPOSALS.get(pid)
        if not p:
            return None, "unknown proposal"
        if p["status"] != "approved":
            return None, "apply requires an approved proposal (status is " + p["status"] + ")"
        p["status"] = "applied"
        p["simulated"] = (f"Simulated: {p['action']} on {len(p['scope'])} builder(s). "
                          "Nothing was changed on any real system.")
        APPLIED.add(pid)
        COUNTERS["applies"] += 1
    audit("apply", proposal=pid, action=p["action"], builders=len(p["scope"]), simulated=True)
    return p, ""
