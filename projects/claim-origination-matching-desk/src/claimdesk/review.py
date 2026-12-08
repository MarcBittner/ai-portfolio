"""Review queue and a hash-chained audit log, both in memory."""

from __future__ import annotations

import hashlib
import json
import threading
import time


class Audit:
    def __init__(self) -> None:
        self.entries: list[dict] = []
        self._lock = threading.Lock()

    def add(self, event: str, detail: dict) -> dict:
        with self._lock:
            prev = self.entries[-1]["hash"] if self.entries else "0" * 64
            body = {"n": len(self.entries) + 1, "ts": int(time.time()), "event": event,
                    "detail": detail, "prev": prev}
            body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            self.entries.append(body)
            return body

    def verify(self) -> bool:
        prev = "0" * 64
        for e in self.entries:
            core = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or e["hash"] != hashlib.sha256(
                    json.dumps(core, sort_keys=True).encode()).hexdigest():
                return False
            prev = e["hash"]
        return True


class Queue:
    def __init__(self, audit: Audit) -> None:
        self.audit = audit
        self.cases: dict[str, dict] = {}
        self._lock = threading.Lock()

    def submit(self, notice_id: str, case: dict, memo: dict) -> dict:
        with self._lock:
            cid = f"C-{len(self.cases) + 1:03d}"
            status = {"refer": "pending_review", "needs_info": "needs_info",
                      "decline": "auto_declined"}[case["verdict"]]
            rec = {"id": cid, "notice": notice_id, "status": status, "case": case, "memo": memo,
                   "decision": None}
            self.cases[cid] = rec
        self.audit.add("case_created", {"case": cid, "notice": notice_id, "verdict": case["verdict"]})
        return rec

    def decide(self, cid: str, approve: bool, reviewer: str, note: str) -> dict:
        with self._lock:
            rec = self.cases.get(cid)
            if rec is None:
                raise KeyError(cid)
            if rec["status"] != "pending_review":
                raise ValueError(f"case is {rec['status']}, only pending_review can be decided")
            rec["status"] = "opened" if approve else "rejected"
            rec["decision"] = {"reviewer": reviewer, "note": note, "approve": approve}
        self.audit.add("case_decided", {"case": cid, "approve": approve, "reviewer": reviewer})
        return rec

    def list(self) -> list[dict]:
        with self._lock:
            return list(self.cases.values())
