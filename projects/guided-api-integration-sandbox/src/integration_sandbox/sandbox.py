"""A deterministic mock screening API plus a simulated customer webhook receiver.

Time is a logical clock in seconds, so a run is reproducible and nothing sleeps.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from collections import OrderedDict
from typing import Any

from .data import CUSTOMERS, SECRET, STALE_SECRET, WORKERS
from .hris import map_worker
from .signing import sign, verify

MODES = {
    "healthy": "Receiver verifies the signature, answers 200 and de-duplicates on event id.",
    "stale_secret": "Receiver still holds the signing secret from before a rotation.",
    "slow_receiver": "Receiver does its work synchronously and answers after the 5 s timeout; it is not idempotent.",
    "late_retry": "Receiver is mid-deploy (503) for the first event; it applies events in arrival order.",
}
RETRY_AT = [0, 60, 360, 2160]
TIMEOUT_MS = 5000
STATUS_OF = {"report.created": "pending", "report.processing": "processing", "report.completed": "complete"}
SCHEMA = """
CREATE TABLE candidates(id TEXT, external_id TEXT, package TEXT, state TEXT, created_at INT);
CREATE TABLE reports(id TEXT, candidate_id TEXT, package TEXT, status TEXT, result TEXT, completed_at INT);
CREATE TABLE events(id TEXT, seq INT, type TEXT, report_id TEXT, created_at INT);
CREATE TABLE deliveries(event_id TEXT, seq INT, type TEXT, report_id TEXT, attempt INT, at INT,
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
        self.events.append({"id": f"evt_{seq:03d}", "seq": seq, "type": typ, "report_id": rid,
                            "created_at": at, "data": data})

    def submit(self) -> None:
        enabled = self.customer["packages"]
        n = 0
        for key in self.customer["workers"]:
            m = map_worker(WORKERS[key], enabled)
            if not m["ok"]:
                self.rejected.append({"worker": key, "status": 422, "issues": m["issues"]})
                continue
            n += 1
            p = m["payload"]
            t0 = 10 * n
            cid, rid = f"cand_{n:03d}", f"rpt_{n:03d}"
            result = "clear" if n == 1 else "consider"
            self.accepted.append({"candidate_id": cid, "report_id": rid, "payload": p, "result": result})
            self.db.execute("INSERT INTO candidates VALUES(?,?,?,?,?)",
                            (cid, p["external_id"], p["package"], p["work_location"]["state"], t0))
            self.db.execute("INSERT INTO reports VALUES(?,?,?,?,?,?)",
                            (rid, cid, p["package"], "complete", result, t0 + 90))
            self.platform[rid] = {"status": "complete", "result": result}
            self._event("report.created", rid, t0, {"candidate_id": cid, "package": p["package"]})
            self._event("report.processing", rid, t0 + 5, {"status": "processing"})
            self._event("report.completed", rid, t0 + 90, {"status": "complete", "result": result})
        for e in self.events:
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                            (e["id"], e["seq"], e["type"], e["report_id"], e["created_at"]))

    def _attempt(self, ev: dict[str, Any], i: int) -> tuple[int, int, bool]:
        if self.mode == "slow_receiver" and ev["type"] == "report.completed" and i == 0:
            return 0, 7200, True
        if self.mode == "late_retry" and ev["type"] == "report.processing" and i < 2:
            return 503, 30, False
        return 200, 120, False

    def deliver(self) -> None:
        secret_rx = STALE_SECRET if self.mode == "stale_secret" else SECRET
        idempotent = self.mode == "healthy"
        rows: list[dict[str, Any]] = []
        for ev in self.events:
            body = json.dumps({"id": ev["id"], "type": ev["type"], "report_id": ev["report_id"],
                               "created_at": ev["created_at"], "data": ev["data"]}, sort_keys=True)
            for i, off in enumerate(RETRY_AT):
                at = ev["created_at"] + off
                header = sign(SECRET, at, body)
                sig_ok, _ = verify(secret_rx, header, body, at)
                status, latency, applied_late = self._attempt(ev, i)
                if not sig_ok:
                    status, latency, applied_late = 401, 40, False
                rows.append({"event_id": ev["id"], "seq": ev["seq"], "type": ev["type"], "report_id": ev["report_id"],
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
                v = view.setdefault(r["report_id"], {"status": None, "completions": 0})
                v["status"] = STATUS_OF[r["type"]]
                v["completions"] += r["type"] == "report.completed"
            r["effect"] = effect
            del r["_applies"]
        self.deliveries = rows
        self.customer_view = view
        for r in rows:
            self.db.execute("INSERT INTO deliveries VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (r["event_id"], r["seq"], r["type"], r["report_id"], r["attempt"], r["at"],
                             r["http_status"], r["latency_ms"], r["sig_ok"], r["effect"]))

    def summary(self) -> dict[str, Any]:
        mismatches = []
        for rid, p in self.platform.items():
            c = self.customer_view.get(rid, {"status": None, "completions": 0})
            if c["status"] != p["status"]:
                mismatches.append({"report_id": rid, "kind": "status", "platform": p["status"],
                                   "customer": c["status"] or "never updated"})
            if c["completions"] > 1:
                mismatches.append({"report_id": rid, "kind": "duplicate_completion", "platform": 1,
                                   "customer": c["completions"]})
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
