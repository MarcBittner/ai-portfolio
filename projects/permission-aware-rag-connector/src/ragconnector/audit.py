"""Hash-chained, content-free telemetry: who, which record ids, which verdict. Never question or document text."""
import hashlib
import json
import threading
from collections import deque

_LOCK = threading.Lock()
_LOG: deque = deque(maxlen=200)
_KEY_ORDER = ("n", "user", "question_hash", "verdict", "records_used", "hidden_count", "tier", "ms", "prev")


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps([entry[k] for k in _KEY_ORDER]).encode()).hexdigest()[:16]


def append(user: str, question: str, verdict: str, records: list[str], hidden: int, tier: str, ms: int) -> dict:
    with _LOCK:
        last = _LOG[-1] if _LOG else {"n": 0, "hash": "genesis"}
        e = {"n": last["n"] + 1, "user": user, "question_hash": hashlib.sha256(question.encode()).hexdigest()[:10],
             "verdict": verdict, "records_used": records, "hidden_count": hidden, "tier": tier, "ms": ms, "prev": last["hash"]}
        e["hash"] = _digest(e)
        _LOG.append(e)
        return e


def entries() -> list[dict]:
    with _LOCK:
        return [dict(e) for e in _LOG]


def verify(log: list[dict]) -> dict:
    prev = log[0]["prev"] if log else ""
    for e in log:
        if e["prev"] != prev or _digest(e) != e["hash"]:
            return {"ok": False, "broken_at": e["n"], "checked": len(log)}
        prev = e["hash"]
    return {"ok": True, "broken_at": None, "checked": len(log)}
