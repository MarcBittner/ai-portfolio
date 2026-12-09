"""Stand-in for an unreliable scheduling API, plus the client that survives it."""
from __future__ import annotations

import hashlib
import json


class FlakyScheduler:
    """Per request key: first call is a 503, the second stores the record but loses the response, the third answers."""

    def __init__(self) -> None:
        self.calls: dict[str, int] = {}
        self.records: dict[str, dict] = {}

    def create(self, key: str, body: dict) -> dict:
        n = self.calls[key] = self.calls.get(key, 0) + 1
        if n == 1:
            raise ConnectionError("503 service unavailable")
        if key not in self.records:
            self.records[key] = {"id": f"APT-{1000 + len(self.records)}", **body}
        if n == 2:
            raise TimeoutError("response lost after the write")
        return self.records[key]


def idempotency_key(note: str, body: dict) -> str:
    return hashlib.sha256((note + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16]


def send(api: FlakyScheduler, key: str, body: dict, attempts: int = 4) -> dict:
    log = []
    for i in range(1, attempts + 1):
        try:
            record = api.create(key, body)
            log.append(f"attempt {i}: created {record['id']}")
            return {"ok": True, "record": record, "log": log, "records_for_key": sum(1 for k in api.records if k == key)}
        except (ConnectionError, TimeoutError) as e:
            log.append(f"attempt {i}: {e}; retrying with the same key {key}")
    return {"ok": False, "record": None, "log": log, "records_for_key": 0}
