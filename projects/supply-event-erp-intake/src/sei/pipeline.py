from __future__ import annotations

import threading
from datetime import UTC, datetime

from .contract import InventoryEvent, payload_hash, problems, signed_delta, stream_of
from .erp import ErpReplyLost, ErpUnavailable, SimulatedErp

MAX_ATTEMPTS = 5

RECEIVED, WAITING, PENDING_ERP, POSTED, QUARANTINED, DEAD = "received", "waiting_for_earlier", "pending_erp", "posted", "quarantined", "dead_letter"


class Pipeline:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.erp = SimulatedErp()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.erp.reset()
            self.events: dict[str, dict] = {}
            self.next_seq: dict[str, int] = {}
            self.step = 0

    def _note(self, rec: dict, what: str) -> None:
        self.step += 1
        rec["trace"].append({"step": self.step, "at": datetime.now(UTC).strftime("%H:%M:%S"), "what": what})

    def ingest(self, raw: dict) -> tuple[int, dict]:
        with self.lock:
            eid = raw.get("event_id") if isinstance(raw.get("event_id"), str) else None
            if not eid:
                return 422, {"error": "event_id is required: it is the idempotency key", "problems": problems(raw)}
            h = payload_hash(raw)
            if eid in self.events:
                rec = self.events[eid]
                if rec["payload_hash"] == h:
                    self._note(rec, "duplicate delivery ignored, no new transaction")
                    return 200, {**self._view(rec), "duplicate": True}
                if rec["status"] != QUARANTINED:
                    return 409, {"error": "event_id already used with a different payload", "event_id": eid}
            rec = self.events.get(eid) or {"event_id": eid, "trace": [], "attempts": 0, "last_error": None}
            rec.update(raw=raw, payload_hash=h, stream=None, delta=None, doc_no=None)
            self.events[eid] = rec
            self._note(rec, "received")
            probs = problems(raw)
            if probs:
                rec["status"], rec["problems"] = QUARANTINED, probs
                self._note(rec, "failed the data contract: " + ", ".join(p["field"] for p in probs) + "; held for correction")
                return 202, self._view(rec)
            ev = InventoryEvent.model_validate(raw)
            rec.update(problems=[], stream=stream_of(ev.sku, ev.location), delta=signed_delta(ev), seq=ev.seq, status=RECEIVED)
            clash = ev.seq < self.next_seq.get(rec["stream"], 1) or any(
                r is not rec and r["stream"] == rec["stream"] and r.get("seq") == ev.seq and r["status"] != QUARANTINED for r in self.events.values()
            )
            if clash:
                rec["status"] = QUARANTINED
                rec["problems"] = [{"field": "seq", "problem": f"seq {ev.seq} already used in {rec['stream']}", "kind": "contract"}]
                self._note(rec, "seq already used in this stream; held for correction")
                return 202, self._view(rec)
            self._note(rec, "passed the data contract")
            self._advance(rec["stream"])
            return 202, self._view(rec)

    def complete(self, eid: str, fields: dict) -> tuple[int, dict]:
        with self.lock:
            rec = self.events.get(eid)
            if not rec:
                return 404, {"error": "unknown event"}
            if rec["status"] != QUARANTINED:
                return 409, {"error": "only quarantined events can be corrected"}
            return self.ingest({**rec["raw"], **fields, "event_id": eid})

    def _advance(self, stream: str | None, retry: bool = False) -> None:
        if not stream:
            return
        while True:
            want = self.next_seq.get(stream, 1)
            nxt = next((r for r in self.events.values() if r["stream"] == stream and r.get("seq") == want and r["status"] not in (POSTED, QUARANTINED)), None)
            for r in self.events.values():
                if r["stream"] == stream and r["status"] == RECEIVED and r.get("seq", 0) > want:
                    r["status"] = WAITING
                    self._note(r, f"holding: expected seq {want} in {stream} first")
            if nxt is None or nxt["status"] == DEAD or (nxt["status"] == PENDING_ERP and not retry):
                return
            if not self._post(nxt):
                return
            self.next_seq[stream] = want + 1

    def _post(self, rec: dict) -> bool:
        rec["attempts"] += 1
        try:
            txn = self.erp.post(rec["event_id"], rec["stream"], rec["delta"])
        except ErpReplyLost as e:
            return self._fail(rec, f"{e}; will retry with the same key")
        except ErpUnavailable as e:
            return self._fail(rec, str(e))
        rec.update(status=POSTED, doc_no=txn["doc_no"], last_error=None)
        self._note(rec, f"posted to ERP as {txn['doc_no']} (attempt {rec['attempts']})")
        return True

    def _fail(self, rec: dict, why: str) -> bool:
        rec["last_error"] = why
        if rec["attempts"] >= MAX_ATTEMPTS:
            rec["status"] = DEAD
            self._note(rec, f"attempt {rec['attempts']} failed: {why}; moved to dead letter")
        else:
            rec["status"] = PENDING_ERP
            self._note(rec, f"attempt {rec['attempts']} failed: {why}")
        return False

    def retry_pass(self) -> dict:
        with self.lock:
            before = sum(1 for r in self.events.values() if r["status"] == POSTED)
            for stream in sorted({r["stream"] for r in self.events.values() if r["stream"]}):
                self._advance(stream, retry=True)
            return {"posted_now": sum(1 for r in self.events.values() if r["status"] == POSTED) - before}

    def replay(self, eid: str) -> tuple[int, dict]:
        with self.lock:
            rec = self.events.get(eid)
            if not rec or rec["status"] != DEAD:
                return 409, {"error": "only dead-letter events can be replayed"}
            rec.update(attempts=0, status=PENDING_ERP)
            self._note(rec, "replayed by an operator with the same key")
            self._advance(rec["stream"], retry=True)
            return 200, self._view(rec)

    def set_erp(self, outage: bool | None, lose_next_reply: bool | None) -> dict:
        with self.lock:
            if outage is not None:
                self.erp.outage = outage
            if lose_next_reply is not None:
                self.erp.lose_next_reply = lose_next_reply
            return {"outage": self.erp.outage, "lose_next_reply": self.erp.lose_next_reply}

    @staticmethod
    def _view(rec: dict) -> dict:
        keys = ("event_id", "status", "stream", "seq", "delta", "doc_no", "attempts", "last_error", "problems")
        return {k: rec.get(k) for k in keys}

    def events_view(self) -> list[dict]:
        with self.lock:
            return [self._view(r) for r in self.events.values()]

    def trace(self, eid: str) -> dict | None:
        with self.lock:
            rec = self.events.get(eid)
            return None if not rec else {**self._view(rec), "trace": rec["trace"]}

    def dashboard(self) -> dict:
        with self.lock:
            by_status: dict[str, int] = {}
            reasons: dict[str, int] = {}
            for r in self.events.values():
                by_status[r["status"]] = by_status.get(r["status"], 0) + 1
                if r["status"] in (PENDING_ERP, DEAD) and r["last_error"]:
                    reasons[r["last_error"]] = reasons.get(r["last_error"], 0) + 1
                for p in r.get("problems") or []:
                    key = f"contract: {p['field']} {p['problem']}"
                    reasons[key] = reasons.get(key, 0) + 1
            expected: dict[str, int] = {}
            for r in self.events.values():
                if r["status"] == POSTED:
                    expected[r["stream"]] = expected.get(r["stream"], 0) + r["delta"]
            erp_on_hand = self.erp.on_hand()
            drift = {s: {"events": expected.get(s, 0), "erp": erp_on_hand.get(s, 0)} for s in set(expected) | set(erp_on_hand) if expected.get(s, 0) != erp_on_hand.get(s, 0)}
            return {
                "by_status": by_status,
                "failure_reasons": reasons,
                "erp": {"outage": self.erp.outage, "lose_next_reply": self.erp.lose_next_reply, "calls": self.erp.calls, "transactions": len(self.erp.transactions)},
                "duplicate_erp_transactions": self.erp.duplicates(),
                "stream_totals": expected,
                "drift_vs_erp": drift,
                "max_attempts": MAX_ATTEMPTS,
            }
