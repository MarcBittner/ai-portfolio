"""Traces in SQLite, one in-memory database per visitor, seeded with a week of invented production traffic."""
import json
import random
import sqlite3
import threading
from collections import OrderedDict

from .data import CASES

SCHEMA = """CREATE TABLE trace (
  id INTEGER PRIMARY KEY, day INTEGER, source TEXT, question TEXT, version TEXT, status TEXT, flag TEXT,
  latency_ms INTEGER, tokens_in INTEGER, tokens_out INTEGER, cost_usd REAL, detail TEXT)"""
DAILY = """SELECT day, COUNT(*) AS answers,
  ROUND(100.0 * SUM(status = 'error') / COUNT(*), 1) AS error_pct,
  ROUND(100.0 * SUM(flag = 'unsupported') / COUNT(*), 1) AS unsupported_pct,
  ROUND(100.0 * SUM(flag = 'gave up') / COUNT(*), 1) AS gave_up_pct,
  ROUND(AVG(latency_ms) / 1000.0, 1) AS mean_s, MAX(latency_ms) / 1000.0 AS max_s,
  SUM(tokens_in + tokens_out) AS tokens, ROUND(SUM(cost_usd) * 1000 / COUNT(*), 4) AS usd_per_1000
FROM trace GROUP BY day ORDER BY day"""
SLOS = [
    {"metric": "error_pct", "name": "Model call errors", "limit": 2.0, "unit": "%",
     "runbook": ["Filter traces to status error and read the model span.",
                 "If the gateway timed out, check its health and shift to the fallback model.",
                 "Confirm users saw quoted responses with a fallback label, not a blank answer.",
                 "Note the start and end time on the incident."]},
    {"metric": "unsupported_pct", "name": "Claims without support", "limit": 10.0, "unit": "%",
     "runbook": ["Open a flagged trace and compare each claim with the cited response.",
                 "Add the question to the test cases with the responses it should rest on.",
                 "Run the release check against the previous prompt version.",
                 "If the previous version passes the case, roll the prompt back."]},
    {"metric": "gave_up_pct", "name": "Said no evidence although some existed", "limit": 15.0, "unit": "%",
     "runbook": ["Check the retrieve span: were the right responses returned?",
                 "If not, fix retrieval. If they were, the prompt or the model gave up.",
                 "Add the question to the test cases and compare prompt versions."]},
    {"metric": "max_s", "name": "Slowest answer", "limit": 20.0, "unit": "s",
     "runbook": ["Find the slow trace and see which span took the time.",
                 "Model span slow: check the queue on the model server and cap output tokens."]},
]
MAX_VISITORS, MAX_ROWS = 100, 600


def seed(db: sqlite3.Connection) -> None:
    rng = random.Random(7)
    asked = [c["question"] for c in CASES if c["gold"]]
    for day in range(1, 8):
        for _ in range(40):
            latency = int(rng.lognormvariate(8.4, 0.35))
            status, flag = "ok", ""
            roll = rng.random()
            if day == 5 and roll < 0.14:
                status, latency = "error", 30000 + rng.randrange(900)
            elif day >= 6 and roll < 0.19:
                flag = "unsupported"
            elif roll > 0.93:
                flag = "gave up"
            tin, tout = rng.randrange(150, 260), rng.randrange(8, 120)
            add(db, {"day": day, "source": "sample traffic", "question": rng.choice(asked),
                     "version": "v1" if day >= 6 else "v2", "status": status, "flag": flag, "latency_ms": latency,
                     "tokens_in": tin, "tokens_out": tout, "cost_usd": (tin * 0.15 + tout * 0.6) / 1e6, "detail": None})


def add(db: sqlite3.Connection, row: dict) -> int:
    cols = list(row)
    cur = db.execute(f"INSERT INTO trace ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                     [row[c] for c in cols])
    db.execute("DELETE FROM trace WHERE id <= ?", (cur.lastrowid - MAX_ROWS,))
    return cur.lastrowid


class Visitor:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute(SCHEMA)
        seed(self.db)
        self.cases: list[dict] = []
        self.lock = threading.Lock()

    def record(self, out: dict, gave_up: bool, unsupported: bool) -> int:
        flag = "unsupported" if unsupported else "gave up" if gave_up else ""
        with self.lock:
            return add(self.db, {
                "day": 7, "source": "your question", "question": out["question"], "version": out["prompt"],
                "status": out["status"], "flag": flag, "latency_ms": out["latency_ms"],
                "tokens_in": out["tokens_in"], "tokens_out": out["tokens_out"], "cost_usd": out["cost_usd"],
                "detail": json.dumps({k: out[k] for k in ("spans", "answer", "raw", "hits", "model", "source")})})

    def overview(self) -> dict:
        with self.lock:
            days = [dict(r) for r in self.db.execute(DAILY)]
            recent = [dict(r) for r in self.db.execute(
                "SELECT id, day, source, question, version, status, flag, latency_ms, tokens_in, tokens_out, cost_usd "
                "FROM trace WHERE source = 'your question' OR flag != '' OR status != 'ok' ORDER BY id DESC LIMIT 25")]
        alerts = []
        for slo in SLOS:
            over = [d["day"] for d in days if d[slo["metric"]] > slo["limit"]]
            alerts.append({**slo, "days_over": over, "latest": days[-1][slo["metric"]]})
        return {"days": days, "traces": recent, "alerts": alerts, "sql": DAILY}

    def trace(self, trace_id: int) -> dict | None:
        with self.lock:
            row = self.db.execute("SELECT * FROM trace WHERE id = ?", (trace_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["detail"] = json.loads(d["detail"]) if d["detail"] else None
        return d


_VISITORS: OrderedDict[str, Visitor] = OrderedDict()
_LOCK = threading.Lock()


def visitor(session: str) -> Visitor:
    with _LOCK:
        if session not in _VISITORS:
            _VISITORS[session] = Visitor()
            while len(_VISITORS) > MAX_VISITORS:
                _VISITORS.popitem(last=False)
        _VISITORS.move_to_end(session)
        return _VISITORS[session]
