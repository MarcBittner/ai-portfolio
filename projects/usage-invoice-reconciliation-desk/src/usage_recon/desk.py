"""Per-session state: the brief is only sent after finance approves it, and every step is chained."""
from __future__ import annotations

import hashlib
import json


class DeskError(Exception):
    def __init__(self, status: int, reason: str):
        self.status, self.reason = status, reason


FINANCE = "finance"


class Desk:
    def __init__(self) -> None:
        self.audit: list[dict] = []
        self.brief: dict | None = None
        self.sent: dict | None = None

    def log(self, actor: str, action: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        body = {"n": len(self.audit) + 1, "actor": actor, "action": action, "detail": detail, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        self.audit.append(body)

    def set_brief(self, brief: dict) -> None:
        self.brief = brief
        self.sent = None
        t = brief["summary"]["tier"]
        self.log("template" if t == "offline" else "model", "brief_drafted",
                 f"{len(brief['affected'])} tenants affected; summary tier {t}")

    def send(self, approver: str, note: str) -> dict:
        if approver != FINANCE:
            raise DeskError(403, f"{approver} cannot send the brief; only finance can")
        if self.brief is None:
            raise DeskError(409, "draft the brief first")
        if self.brief["problems"]:
            raise DeskError(409, "the draft failed its checks; use the template")
        self.sent = {"effective": self.brief["effective"], "tenants": [a["tenant"] for a in self.brief["affected"]],
                     "note": note[:200]}
        self.log(approver, "brief_sent", ",".join(self.sent["tenants"]))
        return self.sent

    def verify_chain(self) -> bool:
        prev = "0" * 64
        for e in self.audit:
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True
