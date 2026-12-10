"""Hash-chained chain-of-custody log."""

import hashlib
import json
import time


class Custody:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @staticmethod
    def _digest(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def add(self, what: str, artifact: str, detail: str) -> None:
        prev = self.entries[-1]["hash"] if self.entries else ""
        body = {"time": time.strftime("%H:%M:%S", time.gmtime()), "what": what, "artifact": artifact, "detail": detail}
        self.entries.append({**body, "hash": self._digest(prev, body)})

    def verify(self) -> int | None:
        """Index of the first entry that no longer matches, or None."""
        prev = ""
        for i, entry in enumerate(self.entries):
            body = {k: v for k, v in entry.items() if k != "hash"}
            if self._digest(prev, body) != entry["hash"]:
                return i
            prev = entry["hash"]
        return None
