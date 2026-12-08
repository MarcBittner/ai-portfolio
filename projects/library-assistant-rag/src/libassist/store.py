"""In-memory audit log, overrides and proposals. Resets on restart by design."""

import threading
import time
from collections import deque

_lock = threading.Lock()
AUDIT: deque = deque(maxlen=500)
EVENTS: dict[str, dict] = {}
PROPOSALS: dict[str, dict] = {}
COUNTERS = {"asks": 0, "refusals": 0, "escalations": 0, "model_calls": 0,
            "model_errors": 0, "verifier_overrides": 0, "staff_overrides": 0}
STARTED = time.time()
_seq = {"event": 0, "ticket": 0}


def audit(kind: str, **fields) -> None:
    with _lock:
        AUDIT.appendleft({"t": time.strftime("%H:%M:%S", time.gmtime()), "kind": kind,
                          **fields})


def record(result: dict) -> dict:
    with _lock:
        _seq["event"] += 1
        eid = f"ev{_seq['event']:04d}"
        EVENTS[eid] = result
        if len(EVENTS) > 300:
            EVENTS.pop(next(iter(EVENTS)))
        COUNTERS["asks"] += 1
        COUNTERS["refusals"] += result["disposition"] == "refuse"
        COUNTERS["escalations"] += result["disposition"] == "escalate"
        COUNTERS["model_calls"] += result["model_called"]
        COUNTERS["model_errors"] += result["tier"] == "error"
        COUNTERS["verifier_overrides"] += result["overridden"]
        if "proposal" in result:
            pid = f"pr{_seq['event']:04d}"
            result["proposal"]["id"] = pid
            PROPOSALS[pid] = result["proposal"]
    result["event_id"] = eid
    audit("ask", event=eid, disposition=result["disposition"],
          reason=result["reason"], source=result["answer_source"])
    return result


def decide_proposal(pid: str, approve: bool) -> dict | None:
    with _lock:
        p = PROPOSALS.get(pid)
        if not p or p["status"] != "proposed":
            return None
        p["status"] = "approved" if approve else "rejected"
        if approve:
            _seq["ticket"] += 1
            p["simulated"] = (f"TKT-{_seq['ticket']:04d} would be opened for staff. "
                              "Simulated: nothing was sent.")
    audit("proposal", proposal=pid, status=p["status"])
    return p


def override(event_id: str, disposition: str, note: str) -> dict | None:
    with _lock:
        ev = EVENTS.get(event_id)
        if not ev:
            return None
        ev["staff_override"] = {"disposition": disposition, "note": note[:200]}
        COUNTERS["staff_overrides"] += 1
    audit("override", event=event_id, was=ev["disposition"], now=disposition,
          note=note[:80])
    return ev["staff_override"]
