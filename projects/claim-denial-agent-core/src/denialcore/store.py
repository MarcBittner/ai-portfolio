"""In-memory runs, approval queue and hash-chained audit log. Everything resets on restart."""

import hashlib
import json
import threading
import time

MAX_AUDIT = 4000
GENESIS = "0" * 64


class Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.audit: list[dict] = []
        self.reviews: list[dict] = []
        self.runs: dict[str, dict] = {}
        self.submitted: dict[str, str] = {}

    def log(self, sid: str, claim_id: str, kind: str, detail: dict) -> dict:
        prev = self.audit[-1]["hash"] if self.audit else GENESIS
        body = {"seq": len(self.audit) + 1, "ts": int(time.time()), "session": sid, "claim": claim_id,
                "kind": kind, "detail": detail, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        self.audit.append(body)
        return body

    def add_review(self, sid: str, claim_id: str, reason: str, proposed: dict) -> dict:
        if len(self.audit) >= MAX_AUDIT:
            self.audit.clear()
            self.reviews.clear()
            self.runs.clear()
            self.submitted.clear()
        item = {"id": len(self.reviews) + 1, "session": sid, "claim": claim_id, "reason": reason,
                "proposed": proposed, "status": "pending", "note": ""}
        self.reviews.append(item)
        return item

    def approve(self, review_id: int, note: str) -> dict | None:
        for r in self.reviews:
            if r["id"] == review_id and r["status"] == "pending":
                r["status"], r["note"] = "approved", note
                return r
        return None

    def verify_chain(self) -> dict:
        prev = GENESIS
        for e in self.audit:
            body = {k: v for k, v in e.items() if k != "hash"}
            ok = e["prev"] == prev and hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() == e["hash"]
            if not ok:
                return {"ok": False, "broken_at": e["seq"]}
            prev = e["hash"]
        return {"ok": True, "entries": len(self.audit)}
