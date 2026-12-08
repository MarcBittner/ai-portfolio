"""Per-visitor change requests and a hash-chained audit log, in memory."""

from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict

MAX_SESSIONS = 200


class ChangeError(Exception):
    pass


class Session:
    def __init__(self) -> None:
        self.change: dict | None = None
        self.log: list[dict] = []
        self.count = 0

    def record(self, actor: str, action: str, target: str) -> None:
        prev = self.log[-1]["hash"] if self.log else "0" * 64
        entry = {"seq": len(self.log) + 1, "actor": actor, "action": action, "target": target, "prev": prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        self.log.append(entry)

    def propose(self, brand: str, gates: list[dict]) -> dict:
        self.count += 1
        blocked = [g["id"] for g in gates if not g["ok"]]
        self.change = {"id": f"CHG-{self.count}", "brand": brand,
                       "status": "blocked" if blocked else "proposed", "blocked_by": blocked}
        self.record("planner", "blocked" if blocked else "proposed", f"{self.change['id']} {brand}")
        return self.change

    def _current(self, change_id: str) -> dict:
        if not self.change or self.change["id"] != change_id:
            raise ChangeError("unknown change; plan the request again")
        return self.change

    def approve(self, change_id: str, approver: str) -> dict:
        change = self._current(change_id)
        if change["status"] != "proposed":
            raise ChangeError(f"cannot approve a {change['status']} change")
        change["status"] = "approved"
        self.record(approver, "approved", change_id)
        return change

    def sync(self, change_id: str) -> dict:
        change = self._current(change_id)
        if change["status"] != "approved":
            raise ChangeError(f"sync refused: change is {change['status']}, not approved")
        change["status"] = "synced"
        self.record("argocd (simulated)", "synced", change_id)
        return change


class Store:
    def __init__(self) -> None:
        self._items: OrderedDict[str, Session] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> Session:
        with self._lock:
            session = self._items.pop(key, None) or Session()
            self._items[key] = session
            while len(self._items) > MAX_SESSIONS:
                self._items.popitem(last=False)
            return session
