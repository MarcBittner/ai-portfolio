from __future__ import annotations

import hashlib
import json


class Audit:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def add(self, who: str, action: str, subject: str) -> None:
        prev = self.entries[-1]["hash"] if self.entries else ""
        body = {"n": len(self.entries) + 1, "who": who, "action": action, "subject": subject}
        digest = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()
        self.entries.append(body | {"hash": digest})

    def verify(self) -> bool:
        prev = ""
        for e in self.entries:
            body = {k: e[k] for k in ("n", "who", "action", "subject")}
            if hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True
