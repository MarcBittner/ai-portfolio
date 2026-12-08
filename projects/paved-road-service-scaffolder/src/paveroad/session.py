from __future__ import annotations

import hashlib
import json
from collections import OrderedDict

from . import generate, rules
from .intake import extract

MAX_SESSIONS = 200
MAX_EXPLAINS = 30


class SessionError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


class Session:
    def __init__(self, text: str, source: str):
        self.text, self.source = text, source
        self.spec, self.evidence = extract(text)
        self.status = "drafted"
        self.approver = ""
        self.audit: list[dict] = []
        self.explains = 0
        self._log("system", "draft", self.spec["name"], f"extracted from {source}")

    def _log(self, actor: str, action: str, target: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"seq": len(self.audit) + 1, "actor": actor, "action": action, "target": target, "detail": detail, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.audit.append(entry)

    def findings(self) -> list[dict]:
        return rules.evaluate(self.spec)

    def blocking(self) -> list[dict]:
        return [f for f in self.findings() if f["severity"] == "block"]

    def fix(self, rule_id: str | None, actor: str = "requester") -> None:
        if self.status in ("approved", "provisioned"):
            raise SessionError("the spec is frozen once approved")
        ids = [f["rule_id"] for f in self.findings()]
        if rule_id is not None:
            if rule_id not in ids:
                raise SessionError("that finding is not open", 404)
            ids = [rule_id]
        for rid in ids:
            self.spec = rules.apply_fix(self.spec, rid)
            self._log(actor, "fix", rid, rules.RULES[rid].fix_text)
        self.status = "drafted"

    def approve(self, approver: str) -> None:
        approver = approver.strip()
        if not approver:
            raise SessionError("approver name required", 422)
        if self.status == "provisioned":
            raise SessionError("already provisioned")
        open_ = self.blocking()
        if open_:
            raise SessionError(f"{len(open_)} blocking finding(s) still open: " + ", ".join(f["rule_id"] for f in open_))
        self.status, self.approver = "approved", approver
        self._log(approver, "approve", self.spec["name"], "approved the generated pack")

    def provision(self) -> dict:
        if self.status != "approved":
            raise SessionError("approve the request before provisioning")
        self.status = "provisioned"
        self._log("platform-bot", "provision", self.spec["name"], "simulated: no cloud call is made")
        return {"simulated": True, "environments": self.spec["envs"]}

    def snapshot(self) -> dict:
        found = self.findings()
        return {"source": self.source, "status": self.status, "approver": self.approver, "request": self.text,
                "spec": self.spec, "evidence": self.evidence, "findings": found,
                "blocking": sum(f["severity"] == "block" for f in found),
                "files": generate.pack(self.spec), "cost": generate.cost(self.spec),
                "roles": rules.derived_roles(self.spec), "audit": self.audit}


class Store:
    def __init__(self):
        self._items: OrderedDict[str, Session] = OrderedDict()

    def put(self, sid: str, s: Session) -> None:
        self._items[sid] = s
        self._items.move_to_end(sid)
        while len(self._items) > MAX_SESSIONS:
            self._items.popitem(last=False)

    def get(self, sid: str) -> Session:
        if sid not in self._items:
            raise SessionError("no analysis yet: draft a request first", 404)
        self._items.move_to_end(sid)
        return self._items[sid]
