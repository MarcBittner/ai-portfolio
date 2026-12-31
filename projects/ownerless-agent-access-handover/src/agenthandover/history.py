"""One agent's history. Each line carries the fingerprint (SHA-256) of the line before it, so a
changed or removed line breaks the chain from that point on."""

import hashlib
import json
from datetime import UTC, datetime

START = "0" * 64


def fingerprint(line: dict) -> str:
    covered = {k: line[k] for k in ("number", "time", "text", "previous")}
    return hashlib.sha256(json.dumps(covered, sort_keys=True).encode()).hexdigest()


class History:
    def __init__(self) -> None:
        self.lines: list[dict] = []

    @property
    def head(self) -> str:
        return self.lines[-1]["fingerprint"] if self.lines else START

    def add(self, text: str, when: datetime | None = None) -> None:
        line = {
            "number": len(self.lines) + 1,
            "time": (when or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M UTC"),
            "text": text,
            "previous": self.head,
        }
        line["fingerprint"] = fingerprint(line)
        self.lines.append(line)

    @staticmethod
    def check(lines: list[dict], last_seen: str | None = None) -> dict:
        """Recompute every fingerprint. Lines cut off the end leave a valid chain, so the caller
        passes the last fingerprint it saw earlier to catch that."""
        previous = START
        for position, line in enumerate(lines, start=1):
            if (line["number"] != position or line["previous"] != previous
                    or line["fingerprint"] != fingerprint(line)):
                return {"ok": False, "lines": len(lines), "first_bad": position}
            previous = line["fingerprint"]
        if last_seen and all(line["fingerprint"] != last_seen for line in lines):
            return {"ok": False, "lines": len(lines), "first_bad": len(lines) + 1}
        return {"ok": True, "lines": len(lines)}

    def trial_with_a_changed_copy(self) -> dict:
        """Change one line in a copy and check it, so the reader sees the check can fail."""
        copy = [dict(line) for line in self.lines]
        copy[1]["text"] = copy[1]["text"] + " (changed)"
        return {"changed_line": 2, "caught_at": self.check(copy).get("first_bad")}
