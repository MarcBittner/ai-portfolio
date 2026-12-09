"""A deterministic mock EHR change feed plus a simulated receiver on the scheduling side.

Time is a logical clock in seconds, so a run is reproducible and nothing sleeps.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from collections import OrderedDict
from typing import Any

from .data import CUSTOMERS, RECORDS, SECRET, STALE_SECRET
from .ehr import map_visit
from .signing import sign, verify

MODES = {
    "healthy": "Change-feed receiver verifies the signature, answers 200 and de-duplicates on event id.",
    "stale_secret": "Receiver still holds the subscription secret from before the EHR vendor rotated it.",
    "slow_receiver": "Receiver does its work synchronously and answers after the 5 s timeout; it is not idempotent.",
    "late_retry": "Receiver is mid-deploy (503) for the first event; it applies events in arrival order.",
}
RETRY_AT = [0, 60, 360, 2160]
TIMEOUT_MS = 5000
STATUS_OF = {"visit.scheduled": "scheduled", "visit.rescheduled": "rescheduled", "visit.cancelled": "cancelled"}
SCHEMA = """
CREATE TABLE visits(id TEXT, external_id TEXT, patient_id TEXT, visit_type TEXT, start_utc TEXT, created_at INT);
CREATE TABLE appointments(id TEXT, visit_id TEXT, visit_type TEXT, status TEXT, reason TEXT, updated_at INT);
CREATE TABLE events(id TEXT, seq INT, type TEXT, appointment_id TEXT, created_at INT);
CREATE TABLE deliveries(event_id TEXT, seq INT, type TEXT, appointment_id TEXT, attempt INT, at INT,
                        http_status INT, latency_ms INT, sig_ok INT, effect INT);
"""


class Run:
    def __init__(self, run_id: str, customer: dict[str, Any], mode: str):
        self.id, self.customer, self.mode = run_id, customer, mode
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.events: list[dict[str, Any]] = []
        self.deliveries: list[dict[str, Any]] = []
        self.platform: dict[str, dict[str, Any]] = {}
        self.customer_view: dict[str, dict[str, Any]] = {}
        self.rejected: list[dict[str, Any]] = []
        self.accepted: list[dict[str, Any]] = []
        self.lock = threading.Lock()

    def _event(self, typ: str, rid: str, at: int, data: dict[str, Any]) -> None:
        seq = len(self.events) + 1
        self.events.append({"id": f"evt_{seq:03d}", "seq": seq, "type": typ, "appointment_id": rid,
                            "created_at": at, "data": data})

    def submit(self) -> None:
        enabled = self.customer["visit_types"]
        n = 0
        for key in self.customer["workers"]:
            m = map_visit(RECORDS[key], enabled)
            if not m["ok"]:
                self.rejected.append({"record": key, "status": 422, "issues": m["issues"]})
                continue
            n += 1
            p = m["payload"]
            t0 = 10 * n
            vid, aid = f"visit_{n:03d}", f"apt_{n:03d}"
            reason = "patient_request" if n == 1 else "clinician_unavailable"
            self.accepted.append({"visit_id": vid, "appointment_id": aid, "payload": p, "reason": reason})
            self.db.execute("INSERT INTO visits VALUES(?,?,?,?,?,?)",
                            (vid, p["external_id"], p["patient_id"], p["visit_type"], p["start_utc"], t0))
            self.db.execute("INSERT INTO appointments VALUES(?,?,?,?,?,?)",
                            (aid, vid, p["visit_type"], "cancelled", reason, t0 + 90))
            self.platform[aid] = {"status": "cancelled", "reason": reason}
            self._event("visit.scheduled", aid, t0, {"visit_id": vid, "visit_type": p["visit_type"]})
            self._event("visit.rescheduled", aid, t0 + 5, {"status": "rescheduled"})
            self._event("visit.cancelled", aid, t0 + 90, {"status": "cancelled", "reason": reason})
        for e in self.events:
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                            (e["id"], e["seq"], e["type"], e["appointment_id"], e["created_at"]))

    def _attempt(self, ev: dict[str, Any], i: int) -> tuple[int, int, bool]:
        if self.mode == "slow_receiver" and ev["type"] == "visit.cancelled" and i == 0:
            return 0, 7200, True
        if self.mode == "late_retry" and ev["type"] == "visit.rescheduled" and i < 2:
            return 503, 30, False
        return 200, 120, False

    def deliver(self) -> None:
        secret_rx = STALE_SECRET if self.mode == "stale_secret" else SECRET
        idempotent = self.mode == "healthy"
        rows: list[dict[str, Any]] = []
        for ev in self.events:
            body = json.dumps({"id": ev["id"], "type": ev["type"], "appointment_id": ev["appointment_id"],
                               "created_at": ev["created_at"], "data": ev["data"]}, sort_keys=True)
            for i, off in enumerate(RETRY_AT):
                at = ev["created_at"] + off
                header = sign(SECRET, at, body)
                sig_ok, _ = verify(secret_rx, header, body, at)
                status, latency, applied_late = self._attempt(ev, i)
                if not sig_ok:
                    status, latency, applied_late = 401, 40, False
                rows.append({"event_id": ev["id"], "seq": ev["seq"], "type": ev["type"], "appointment_id": ev["appointment_id"],
                             "attempt": i + 1, "at": at, "http_status": status, "latency_ms": latency,
                             "sig_ok": int(sig_ok), "signature": header, "body": body,
                             "_applies": sig_ok and (status == 200 or applied_late)})
                if status == 200:
                    break
        rows.sort(key=lambda r: (r["at"], r["seq"]))
        seen: set[str] = set()
        view: dict[str, dict[str, Any]] = {}
        for r in rows:
            effect = 0
            if r["_applies"] and not (idempotent and r["event_id"] in seen):
                effect = 1
                seen.add(r["event_id"])
                v = view.setdefault(r["appointment_id"], {"status": None, "cancellations": 0})
                v["status"] = STATUS_OF[r["type"]]
                v["cancellations"] += r["type"] == "visit.cancelled"
            r["effect"] = effect
            del r["_applies"]
        self.deliveries = rows
        self.customer_view = view
        for r in rows:
            self.db.execute("INSERT INTO deliveries VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (r["event_id"], r["seq"], r["type"], r["appointment_id"], r["attempt"], r["at"],
                             r["http_status"], r["latency_ms"], r["sig_ok"], r["effect"]))

    def summary(self) -> dict[str, Any]:
        mismatches = []
        for rid, p in self.platform.items():
            c = self.customer_view.get(rid, {"status": None, "cancellations": 0})
            if c["status"] != p["status"]:
                mismatches.append({"appointment_id": rid, "kind": "status", "platform": p["status"],
                                   "customer": c["status"] or "never updated"})
            if c["cancellations"] > 1:
                mismatches.append({"appointment_id": rid, "kind": "duplicate_cancellation", "platform": 1,
                                   "customer": c["cancellations"]})
        return {"run_id": self.id, "customer": self.customer["id"], "mode": self.mode,
                "mode_note": MODES[self.mode], "accepted": self.accepted, "rejected": self.rejected,
                "events": self.events,
                "deliveries": [{k: v for k, v in d.items() if k != "body"} for d in self.deliveries],
                "log": self.deliveries, "platform": self.platform, "customer_view": self.customer_view,
                "mismatches": mismatches}

    def query(self, sql: str) -> dict[str, Any]:
        sql = sql.strip().rstrip(";")
        if not sql.lower().startswith("select") or ";" in sql:
            raise ValueError("one SELECT statement only")
        with self.lock:
            self.db.execute("PRAGMA query_only=ON")
            budget = [20000]

            def stop() -> int:
                budget[0] -= 1
                return int(budget[0] < 0)

            self.db.set_progress_handler(stop, 1000)
            try:
                cur = self.db.execute(sql)
                rows = cur.fetchmany(50)
            except sqlite3.OperationalError as e:
                raise ValueError(str(e)) from e
            finally:
                self.db.set_progress_handler(None, 0)
            return {"columns": [c[0] for c in cur.description], "rows": rows, "truncated": len(rows) == 50}


class Store:
    def __init__(self, cap: int = 40):
        self.runs: OrderedDict[str, Run] = OrderedDict()
        self.cap, self.n, self.lock = cap, 0, threading.Lock()

    def run(self, customer_id: str, mode: str) -> Run:
        if mode not in MODES:
            raise KeyError(mode)
        with self.lock:
            self.n += 1
            rid = f"run_{self.n:04d}"
        r = Run(rid, CUSTOMERS[customer_id], mode)
        r.submit()
        r.deliver()
        with self.lock:
            self.runs[rid] = r
            while len(self.runs) > self.cap:
                self.runs.popitem(last=False)
        return r

    def get(self, rid: str) -> Run:
        return self.runs[rid]
