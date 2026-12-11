"""One review session: findings, human approval, simulated apply, hash-chained audit."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from collections import OrderedDict

from . import engine


class SessionError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def fid(f: dict) -> str:
    return f"{f['rule']}:{f['subject']}"


class Session:
    def __init__(self, items: list[dict], source: str):
        self.items = copy.deepcopy(items)
        self.source = source
        self.status: dict[str, str] = {}
        self.audit: list[dict] = []
        self.explains = 0

    def findings(self) -> list[dict]:
        return engine.check(self.items)

    def get(self, pid: str) -> dict:
        for f in self.findings():
            if fid(f) == pid:
                return f
        raise SessionError("no such open finding", 404)

    def _log(self, action: str, pid: str, who: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"n": len(self.audit) + 1, "action": action, "id": pid, "who": who, "at": int(time.time())}
        entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
        self.audit.append(entry)

    def approve(self, pid: str, who: str) -> dict:
        f = self.get(pid)
        if f["blocked"]:
            raise SessionError(f"blocked: {f['blocked']}", 409)
        if not who.strip():
            raise SessionError("an approver name is required", 422)
        self.status[pid] = "approved"
        self._log("approve", pid, who.strip())
        return self.public(f)

    def reject(self, pid: str, who: str) -> dict:
        f = self.get(pid)
        self.status[pid] = "rejected"
        self._log("reject", pid, who.strip() or "anonymous")
        return self.public(f)

    def apply(self, pid: str) -> dict:
        f = self.get(pid)
        if self.status.get(pid) != "approved":
            raise SessionError("approval required before apply", 409)
        before = {fid(x) for x in self.findings()}
        patched = engine.apply_fix(self.items, f["rule"], f["subject"])
        after = {fid(x) for x in engine.check(patched)}
        if pid in after or (after - before):
            raise SessionError("fix did not verify: it would not clear the finding cleanly", 409)
        self.items = patched
        self.status[pid] = "applied"
        self._log("apply (simulated)", pid, "system")
        return {"applied": pid, "cleared": True}

    def public(self, f: dict) -> dict:
        return {**f, "id": fid(f), "status": self.status.get(fid(f), "open")}

    def snapshot(self) -> dict:
        fs = sorted(self.findings(), key=lambda f: (-f["priority"], fid(f)))
        return {
            "source": self.source,
            "items": self.items,
            "columns": engine.COLUMNS,
            "findings": [self.public(f) for f in fs],
            "audit": self.audit,
        }


class Store:
    def __init__(self, cap: int = 200):
        self._items: OrderedDict[str, Session] = OrderedDict()
        self.cap = cap

    def put(self, sid: str, s: Session) -> None:
        self._items[sid] = s
        self._items.move_to_end(sid)
        while len(self._items) > self.cap:
            self._items.popitem(last=False)

    def get(self, sid: str) -> Session:
        if sid not in self._items:
            raise SessionError("unknown session: analyze first", 404)
        self._items.move_to_end(sid)
        return self._items[sid]
