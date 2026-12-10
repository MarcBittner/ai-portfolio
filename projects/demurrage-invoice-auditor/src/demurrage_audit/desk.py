"""Per-visitor state: the applied exceptions, the draft, the approval gate and a hash-chained log."""
from __future__ import annotations

import hashlib
import json
from datetime import date

from demurrage_audit import ai, feeds, rules


class DeskError(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


class Desk:
    def __init__(self):
        self.extra: list[tuple[date, date]] = []
        self.pending: dict | None = None
        self.letter: dict | None = None
        self.sent = False
        self.audit: list[dict] = []

    def run(self) -> dict:
        ing = feeds.ingest()
        return {**rules.audit(ing["events"], extra=self.extra), "feeds": ing["health"]}

    def log(self, who: str, action: str, detail: str):
        entry = {"n": len(self.audit) + 1, "who": who, "action": action, "detail": detail,
                 "prev": self.audit[-1]["hash"] if self.audit else ""}
        entry["hash"] = _digest(entry)
        self.audit.append(entry)

    def verify_chain(self) -> bool:
        prev = ""
        for e in self.audit:
            if e["prev"] != prev or e["hash"] != _digest({k: v for k, v in e.items() if k != "hash"}):
                return False
            prev = e["hash"]
        return True

    def read(self, text: str, visitor: str = "") -> dict:
        out = ai.read_notice(text, visitor)
        self.pending = out["proposal"]
        self.log(out["source"], "notice_read", "exception proposed" if self.pending else "nothing proposed")
        return out

    def apply(self, approver: str) -> dict:
        if not approver.strip():
            raise DeskError(422, "a person has to put their name on an exception")
        if not self.pending:
            raise DeskError(409, "there is no checked exception to apply")
        before = self.run()["totals"]["dispute"]
        self.extra.append((date.fromisoformat(self.pending["from"]), date.fromisoformat(self.pending["to"])))
        self.log(approver.strip()[:40], "exception_applied", f"{self.pending['from']} to {self.pending['to']}")
        self.pending, self.letter, self.sent = None, None, False
        result = self.run()
        return {"before": before, "after": result["totals"]["dispute"], "audit": result}

    def draft(self, visitor: str = "") -> dict:
        self.letter = ai.dispute_letter(self.run(), visitor)
        self.log("template" if self.letter["tier"] == "offline" else "model", "dispute_drafted", self.letter["check"])
        return self.letter

    def send(self, approver: str) -> dict:
        if not approver.strip():
            self.log("unknown", "send_refused", "no approver")
            raise DeskError(403, "a person has to approve the dispute before it is sent")
        if not self.letter or not self.letter["checks_passed"]:
            raise DeskError(409, "draft a dispute that passes its checks first")
        if self.sent:
            raise DeskError(409, "this dispute was already sent")
        self.sent = True
        held = [r["line"] for r in self.run()["lines"] if r["verdict"] == "review"]
        self.log(approver.strip()[:40], "dispute_sent_simulated", f"held for review: {', '.join(held) or 'none'}")
        return {"sent": True, "simulated": True, "held_for_review": held}


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
