"""In-memory audit log, case proposals and isolation budget. Resets on restart by design."""

import threading
import time
from collections import deque

_lock = threading.RLock()
AUDIT: deque = deque(maxlen=500)
PROPOSALS: dict[str, dict] = {}
TICKETS: dict[str, dict] = {}
ISOLATED: set[str] = set()
COUNTERS = {"explains": 0, "model_calls": 0, "proposals": 0, "refused": 0, "applied": 0, "policy_drafts": 0, "rollouts": 0, "rollbacks": 0, "tickets": 0, "closed": 0}
STARTED = time.time()
ISOLATION_BUDGET = 3


def audit(kind: str, **fields) -> None:
    with _lock:
        AUDIT.appendleft({"t": time.strftime("%H:%M:%S", time.gmtime()), "kind": kind, **fields})


def bump(k: str, n: int = 1) -> None:
    with _lock:
        COUNTERS[k] += n


def reset() -> None:
    with _lock:
        AUDIT.clear()
        PROPOSALS.clear()
        TICKETS.clear()
        ISOLATED.clear()
