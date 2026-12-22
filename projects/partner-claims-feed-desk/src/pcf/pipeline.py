"""Both paths, batch file and partner event, become messages on one queue with one idempotent consumer."""

from __future__ import annotations

import hashlib

from . import records
from .queue import LocalQueue, Queue
from .store import Store


class Waiting(Exception):
    """Could succeed later, for example when the roster that names this member arrives."""


class Pipeline:
    def __init__(self, store: Store | None = None, queue: Queue | None = None):
        self.store = store or Store()
        self.queue = queue or LocalQueue()
        self.crash_before_ack = 0

    def load_file(self, name: str, text: str) -> dict:
        sha = hashlib.sha256(text.encode()).hexdigest()
        if self.store.rows("select name from file_load where sha=?", sha):
            self.store.log("file skipped", f"{name}: same bytes already loaded")
            return {"status": "duplicate", "queued": 0}
        try:
            kind, rows = records.parse_file(text)
        except records.BadFile as e:
            self.store.log("file held", f"{name}: {e}")
            return {"status": "held", "queued": 0, "reason": str(e)}
        for n, row in enumerate(rows, 1):
            self.queue.send({"kind": kind, "source": f"{name}#{n}", "record": row})
        self.store.db.execute("insert into file_load values(?,?,?)", (sha, name, len(rows)))
        self.store.log("file queued", f"{name}: {len(rows)} records")
        return {"status": "queued", "queued": len(rows)}

    def accept_event(self, event_id: str, record: dict) -> dict:
        self.queue.send({"kind": "claims", "source": f"event {event_id}", "record": record})
        self.store.log("event accepted", event_id)
        return {"status": "queued", "queued": 1}

    def apply(self, body: dict) -> str:
        rec = body["record"]
        if body["kind"] == "roster":
            if not rec.get("member_id") or not rec.get("practice"):
                raise records.BadRecord("roster row without member or practice")
            return self.store.upsert_member(rec["member_id"], rec["practice"])
        claim = records.claim(rec)
        if not self.store.has_member(claim["member_id"]):
            raise Waiting(f"member {claim['member_id']} is not on any roster yet")
        return self.store.upsert_claim(claim, body["source"])

    def step(self) -> bool:
        msg = self.queue.receive()
        if msg is None:
            return False
        source = msg.body["source"]
        try:
            outcome = self.apply(msg.body)
        except (Waiting, records.BadRecord) as e:
            # Bad records use the same retry budget: a consumer fix can be deployed and the DLQ redriven.
            delay = 30 * 2 ** (msg.receives - 1)
            self.queue.retry(msg.receipt, delay)
            self.store.log("retry", f"{source}: {e} (attempt {msg.receives}, next in {delay}s)")
            return True
        if self.crash_before_ack:
            self.crash_before_ack -= 1
            self.store.log("worker crashed", f"{source}: written ({outcome}) but not acknowledged, will be redelivered")
            return True
        self.queue.delete(msg.receipt)
        self.store.log(outcome.split()[0], f"{source}: {outcome}" + (f" (delivery {msg.receives})" if msg.receives > 1 else ""))
        return True

    def drain(self, limit: int = 2000) -> int:
        done = 0
        while done < limit:
            if self.step():
                done += 1
            elif not (isinstance(self.queue, LocalQueue) and self.queue.advance()):
                break
        return done
