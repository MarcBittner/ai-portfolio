import hashlib
import json
import threading
from collections import OrderedDict
from datetime import UTC, datetime

GENESIS = "0" * 64
MAX_SESSIONS, MAX_ENTRIES = 200, 50
_logs: OrderedDict[str, list[dict]] = OrderedDict()
_lock = threading.Lock()


def digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def record(session: str, event: dict) -> dict:
    with _lock:
        log = _logs.setdefault(session, [])
        _logs.move_to_end(session)
        while len(_logs) > MAX_SESSIONS:
            _logs.popitem(last=False)
        entry = {
            "seq": log[-1]["seq"] + 1 if log else 1,
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "prev": log[-1]["hash"] if log else GENESIS,
            **event,
        }
        entry["hash"] = digest(entry)
        log.append(entry)
        del log[:-MAX_ENTRIES]
        return entry


def entries(session: str) -> list[dict]:
    with _lock:
        return [dict(e) for e in _logs.get(session, [])]


def verify(log: list[dict]) -> int | None:
    """Sequence number of the first entry that breaks the chain, or None."""
    for i, e in enumerate(log):
        if e["hash"] != digest(e) or (i and e["prev"] != log[i - 1]["hash"]):
            return e["seq"]
    return None
