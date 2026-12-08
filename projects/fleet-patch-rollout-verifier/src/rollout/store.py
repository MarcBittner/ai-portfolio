"""Per-visitor demo state (rollout, proposals, audit) kept in memory. Resets on restart by design."""

import contextvars
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable

LOCK = threading.RLock()
MAX_SESSIONS = 200
COUNTERS = {"plans": 0, "waves_run": 0, "halts": 0, "verifies": 0, "explains": 0, "model_calls": 0,
            "model_errors": 0, "verifier_overrides": 0, "approvals": 0, "blocked": 0, "applies": 0}
STARTED = time.time()
_sid: contextvars.ContextVar[str] = contextvars.ContextVar("sid", default="default")
_sessions: OrderedDict[str, dict] = OrderedDict()
FACTORY: Callable[[], dict] = dict


def set_session(sid: str) -> None:
    _sid.set((sid or "default")[:40])


def current() -> dict:
    with LOCK:
        sid = _sid.get()
        s = _sessions.get(sid)
        if s is None:
            s = _sessions[sid] = FACTORY()
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        else:
            _sessions.move_to_end(sid)
        return s


def reset_current() -> None:
    with LOCK:
        _sessions[_sid.get()] = FACTORY()


def new_audit() -> deque:
    return deque(maxlen=200)


def audit(kind: str, **fields) -> None:
    with LOCK:
        current()["audit"].appendleft({"t": time.strftime("%H:%M:%S", time.gmtime()), "kind": kind, **fields})
