import hashlib
import json
from datetime import UTC, datetime


def digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


class Audit:
    def __init__(self):
        self.entries: list[dict] = []

    def add(self, who: str, what: str, target: str, note: str) -> None:
        entry = {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "who": who,
            "what": what,
            "target": target,
            "note": note,
            "prev": self.entries[-1]["hash"] if self.entries else "",
        }
        entry["hash"] = digest(entry)
        self.entries.append(entry)

    def intact(self) -> bool:
        prev = ""
        for e in self.entries:
            if e["prev"] != prev or e["hash"] != digest(e):
                return False
            prev = e["hash"]
        return True
