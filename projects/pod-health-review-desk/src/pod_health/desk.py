"""Per-session state: the memo is only sent after the manager approves it, and every step is chained."""
from __future__ import annotations

import hashlib
import json


class DeskError(Exception):
    def __init__(self, status: int, reason: str):
        self.status, self.reason = status, reason


MANAGER = "manager"


class Desk:
    def __init__(self) -> None:
        self.audit: list[dict] = []
        self.memo: dict | None = None
        self.sent: dict | None = None

    def log(self, actor: str, action: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        body = {"n": len(self.audit) + 1, "actor": actor, "action": action, "detail": detail, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        self.audit.append(body)

    def set_memo(self, memo: dict) -> None:
        self.memo = memo
        self.sent = None
        self.log("model" if memo["summary"]["tier"] != "offline" else "template", "memo_drafted",
                 f"{len(memo['findings'])} findings; summary tier {memo['summary']['tier']}")

    def send(self, approver: str, note: str) -> dict:
        if approver != MANAGER:
            raise DeskError(403, f"{approver} cannot send the update; only the engineering manager can")
        if self.memo is None:
            raise DeskError(409, "draft the memo first")
        if self.memo["problems"]:
            raise DeskError(409, "the draft failed its checks; use the template")
        self.sent = {"to": "Head of Engineering", "findings": [f["item"] for f in self.memo["findings"]],
                     "note": note[:200]}
        self.log(approver, "memo_sent", ",".join(self.sent["findings"]))
        return self.sent

    def verify_chain(self) -> bool:
        prev = "0" * 64
        for e in self.audit:
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True
