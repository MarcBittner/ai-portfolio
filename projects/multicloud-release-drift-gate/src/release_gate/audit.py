"""Append-only, hash-chained change record (in memory in the demo)."""

import hashlib
import json
import threading
from collections import deque
from datetime import UTC, datetime

GENESIS = "0" * 64


def digest(prev, body):
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


class AuditLog:
    def __init__(self, keep=200):
        self.entries = deque(maxlen=keep)
        self.lock = threading.Lock()
        self.seq = 0

    def append(self, **fields):
        with self.lock:
            self.seq += 1
            body = {"seq": self.seq, "at": datetime.now(UTC).isoformat(timespec="seconds"),
                    **fields}
            prev = self.entries[-1]["hash"] if self.entries else GENESIS
            entry = {**body, "prev": prev, "hash": digest(prev, body)}
            self.entries.append(entry)
            return entry


def verify(entries):
    entries = list(entries)
    for i, entry in enumerate(entries):
        body = {k: v for k, v in entry.items() if k not in ("prev", "hash")}
        if entry["hash"] != digest(entry["prev"], body):
            return False
        if i and entry["prev"] != entries[i - 1]["hash"]:
            return False
    return True
