"""SQLite queue. Every finished step is committed with the run's cursor, so a new worker continues where one died."""

import json
import os
import sqlite3
import threading
import time

from . import spec, steps

DB = os.environ.get("HARNESS_DB", "/tmp/harness.db")
LEASE_SECONDS = float(os.environ.get("HARNESS_LEASE", "2"))
MAX_WORKSPACES, MAX_WAITING = 300, 4

TENANTS = {
    "cedar": {"name": "Cedar Mutual (made up)", "refer_at": 2, "max_value": 80000, "spec": """Feature: Motor quote
  Background:
    Given a vehicle worth 24000

  Scenario: Clean driver is approved
    Given a driver aged 40
    When a quote is requested
    Then the quote is approved
    And the premium is under 900

  Scenario: Two claims go to an underwriter
    Given a driver aged 35
    And the customer has 2 previous accidents
    When a quote is requested
    Then the quote is referred

  Scenario: Partner price comes back fast
    Given a driver aged 52
    When a quote is requested
    Then the rating partner answers within 800 ms
"""},
    "lumen": {"name": "Lumen Cover (made up)", "refer_at": 3, "max_value": 60000, "spec": """Feature: Motor quote
  Scenario: Young driver pays more but is approved
    Given a driver aged 22
    When a quote is requested
    Then the quote is approved

  Scenario: Expensive car goes to an underwriter
    Given a driver aged 45
    And a vehicle worth 90000
    When a quote is requested
    Then the quote is referred
"""},
}

lock = threading.RLock()
_db = None


def db() -> sqlite3.Connection:
    global _db
    if _db is None:
        _db = sqlite3.connect(DB, check_same_thread=False, isolation_level=None)
        _db.execute("CREATE TABLE IF NOT EXISTS workspace(id TEXT PRIMARY KEY, seen REAL, doc TEXT)")
        _db.execute("CREATE TABLE IF NOT EXISTS run(id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, tenant TEXT,"
                    " status TEXT, due REAL, worker TEXT, lease REAL, served REAL, doc TEXT)")
        _db.execute("CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, at REAL,"
                    " tenant TEXT, run INTEGER, text TEXT)")
    return _db


def fresh_workspace() -> dict:
    return {t: {"spec": v["spec"], "maps": {}, "quarantine": {}, "model_calls": 0, "tokens": 0, "reused": 0}
            for t, v in TENANTS.items()}


def workspace(ws: str) -> dict:
    with lock:
        row = db().execute("SELECT doc FROM workspace WHERE id=?", (ws,)).fetchone()
        if row:
            db().execute("UPDATE workspace SET seen=? WHERE id=?", (time.time(), ws))
            return json.loads(row[0])
        old = db().execute("SELECT id FROM workspace ORDER BY seen DESC LIMIT -1 OFFSET ?", (MAX_WORKSPACES - 1,))
        for (gone,) in old.fetchall():
            reset(gone)
        doc = fresh_workspace()
        db().execute("INSERT INTO workspace VALUES(?,?,?)", (ws, time.time(), json.dumps(doc)))
        return doc


def save(ws: str, doc: dict):
    with lock:
        db().execute("UPDATE workspace SET doc=? WHERE id=?", (json.dumps(doc), ws))


def reset(ws: str):
    with lock:
        for table, column in (("workspace", "id"), ("run", "ws"), ("event", "ws")):
            db().execute(f"DELETE FROM {table} WHERE {column}=?", (ws,))


def log(ws, tenant, run_id, text):
    db().execute("INSERT INTO event(ws,at,tenant,run,text) VALUES(?,?,?,?,?)", (ws, time.time(), tenant, run_id, text))


def compile_spec(text: str, maps: dict) -> tuple[list[dict], list[str]]:
    scenarios, unknown = spec.parse(text), []
    for s in scenarios:
        for step in s["steps"]:
            found = steps.match(maps.get(step["text"], step["text"]))
            if found:
                step["id"], step["args"] = found
                step["mapped"] = step["text"] in maps
            elif step["text"] not in unknown:
                unknown.append(step["text"])
    return scenarios, unknown


def enqueue(ws: str, tenant: str, repeats: int, delay: int) -> int:
    with lock:
        doc = workspace(ws)[tenant]
        scenarios, unknown = compile_spec(doc["spec"], doc["maps"])
        if unknown:
            raise ValueError(f"spec: no step matches: {unknown[0][:80]}")
        waiting = db().execute("SELECT COUNT(*) FROM run WHERE ws=? AND status!='done'", (ws,)).fetchone()[0]
        if waiting >= MAX_WAITING:
            raise ValueError(f"queue: {MAX_WAITING} runs are already waiting")
        body = {"scenarios": scenarios, "repeats": repeats, "spec": doc["spec"], "maps": dict(doc["maps"]),
                "cursor": 0, "total": repeats * sum(len(s["steps"]) for s in scenarios), "ctx": {}, "failed": None,
                "results": [[] for _ in scenarios], "notes": [None] * len(scenarios), "resumed": 0}
        now = time.time()
        run_id = db().execute("INSERT INTO run(ws,tenant,status,due,lease,served,doc) VALUES(?,?,'queued',?,0,?,?)",
                              (ws, tenant, now + delay, now, json.dumps(body))).lastrowid
        reused = sum(1 for s in scenarios for x in s["steps"] if x["mapped"])
        if reused:
            state = workspace(ws)
            state[tenant]["reused"] += reused * repeats
            save(ws, state)
        log(ws, tenant, run_id, f"queued: {len(scenarios)} scenarios x {repeats}"
            + (f", starts in {delay} s" if delay else ""))
        return run_id


def _position(body, cursor):
    """Work item number -> (repeat, scenario index, step index)."""
    per_repeat = body["total"] // body["repeats"]
    repeat, rest = divmod(cursor, per_repeat)
    for i, s in enumerate(body["scenarios"]):
        if rest < len(s["steps"]):
            return repeat, i, rest
        rest -= len(s["steps"])


def tick(worker: str) -> bool:
    """Do one step of one run. The run served longest ago goes first, so no tenant starves another."""
    with lock:
        now = time.time()
        row = db().execute(
            "SELECT id,ws,tenant,worker,doc FROM run WHERE status!='done' AND due<=? AND (worker IS NULL OR worker=?"
            " OR lease<?) ORDER BY served LIMIT 1", (now, worker, now)).fetchone()
        if not row:
            return False
        run_id, ws, tenant, owner, raw = row
        body = json.loads(raw)
        if owner != worker and body["cursor"]:
            body["resumed"] += 1
            log(ws, tenant, run_id, f"{worker} resumed at step {body['cursor'] + 1} of {body['total']};"
                f" {body['cursor']} finished steps not run again")
        repeat, i, j = _position(body, body["cursor"])
        scenario = body["scenarios"][i]
        step = scenario["steps"][j]
        if j == 0:
            body["ctx"], body["failed"] = {}, None
        if not body["failed"]:
            ok, detail = steps.BY_ID[step["id"]][2](body["ctx"], step["args"], TENANTS[tenant],
                                                    (tenant, run_id, repeat, i))
            if not ok:
                body["failed"] = f"line {step['line']}: {step['text']} ({detail})"
        if j == len(scenario["steps"]) - 1:
            body["results"][i].append(0 if body["failed"] else 1)
            body["notes"][i] = body["failed"] or body["notes"][i]
        body["cursor"] += 1
        status = "done" if body["cursor"] == body["total"] else "running"
        db().execute("UPDATE run SET status=?, worker=?, lease=?, served=?, doc=? WHERE id=?",
                     (status, worker, now + LEASE_SECONDS, now, json.dumps(body), run_id))
        if status == "done":
            passed = sum(map(sum, body["results"]))
            log(ws, tenant, run_id, f"done: {passed} of {body['repeats'] * len(body['scenarios'])} runs passed")
        return True


def crash(ws: str) -> int:
    """Take the running runs away from their worker without letting it finish or release them."""
    with lock:
        rows = db().execute("SELECT id,tenant,doc FROM run WHERE ws=? AND status='running'", (ws,)).fetchall()
        for run_id, tenant, raw in rows:
            db().execute("UPDATE run SET worker='lost', lease=? WHERE id=?", (time.time() + LEASE_SECONDS, run_id))
            log(ws, tenant, run_id, f"worker lost after step {json.loads(raw)['cursor']};"
                f" lease ends in {LEASE_SECONDS:g} s")
        return len(rows)


def runs(ws: str, tenant: str) -> list[dict]:
    rows = db().execute("SELECT id,status,due,doc FROM run WHERE ws=? AND tenant=? ORDER BY id DESC LIMIT 8",
                        (ws, tenant)).fetchall()
    return [{"id": r, "status": "scheduled" if s == "queued" and due > time.time() else s, **json.loads(d)}
            for r, s, due, d in rows]


def events(ws: str) -> list[dict]:
    rows = db().execute("SELECT at,tenant,run,text FROM event WHERE ws=? ORDER BY id DESC LIMIT 60", (ws,)).fetchall()
    return [{"at": a, "tenant": t, "run": r, "text": x} for a, t, r, x in rows]
