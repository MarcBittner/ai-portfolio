"""In-memory audit log, proposals and detection states. Resets on restart by design."""

import threading
import time
from collections import deque

_lock = threading.RLock()
AUDIT: deque = deque(maxlen=500)
PROPOSALS: dict[str, dict] = {}
DETECTIONS: dict[str, dict] = {}
COUNTERS = {"drafts": 0, "model_calls": 0, "model_rejected": 0, "backtests": 0, "tunes": 0, "proposals": 0,
            "refused": 0, "shadow_deploys": 0, "kill_switch": 0}
STARTED = time.time()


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
        DETECTIONS.clear()
