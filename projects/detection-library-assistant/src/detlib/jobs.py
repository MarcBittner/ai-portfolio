"""In-process job queue. A hosted version would put these on Valkey/Redis; here a thread pool keeps the same submit/poll shape."""
import itertools
import threading
import time
from concurrent.futures import ThreadPoolExecutor

_pool = ThreadPoolExecutor(max_workers=2)
_jobs: dict[str, dict] = {}
_lock = threading.Lock()
_ids = itertools.count(1)
MAX_JOBS = 200


def submit(kind: str, fn, *args) -> str:
    with _lock:
        jid = f"j{next(_ids)}"
        if len(_jobs) >= MAX_JOBS:
            _jobs.pop(next(iter(_jobs)))
        _jobs[jid] = {"id": jid, "kind": kind, "state": "queued", "submitted": time.time()}

    def run():
        _jobs[jid]["state"] = "running"
        try:
            _jobs[jid]["result"] = fn(*args)
            _jobs[jid]["state"] = "done"
        except Exception as e:  # noqa: BLE001
            _jobs[jid].update(state="failed", error=type(e).__name__)
        _jobs[jid]["seconds"] = round(time.time() - _jobs[jid]["submitted"], 1)

    _pool.submit(run)
    return jid


def get(jid: str) -> dict | None:
    return _jobs.get(jid)
