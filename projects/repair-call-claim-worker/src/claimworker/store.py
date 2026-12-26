"""The worker's own memory of each call, and the steps that change it."""
import json
import os
import sqlite3
import threading
import time
from contextlib import closing
from datetime import date
from pathlib import Path

from . import admin, reader, rules, sample

CALLS = {c["id"]: c for c in sample.QUEUE}
CLOSED_AS = {"deny": "denied", "refer": "referred", "duplicate": "duplicate"}
# Checking for an earlier authorization and writing a new one must not interleave with another call.
LOCK = threading.RLock()
IDLE_SECONDS = 30 * 60
changed = time.monotonic()


class Refused(Exception):
    """The step does not fit the state of the call."""


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(Path(os.environ.get("DATA_DIR", "/tmp/claimworker")) / "worker.db", isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def reset() -> None:
    global changed
    changed = time.monotonic()
    Path(os.environ.get("DATA_DIR", "/tmp/claimworker")).mkdir(parents=True, exist_ok=True)
    with LOCK, closing(_db()) as c:
        c.executescript("""DROP TABLE IF EXISTS calls; DROP TABLE IF EXISTS steps;
            CREATE TABLE calls (id TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'open', asked TEXT NOT NULL DEFAULT '[]',
              heard TEXT, decision TEXT, number TEXT);
            CREATE TABLE steps (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL, text TEXT NOT NULL);""")
        c.executemany("INSERT INTO calls (id) VALUES (?)", [(i,) for i in CALLS])
        admin.reset()


def reset_if_idle() -> None:
    """Visitors share the calls. Someone who comes later starts at the beginning, not in the middle."""
    with LOCK:
        if time.monotonic() - changed > IDLE_SECONDS:
            reset()


def _load(c: sqlite3.Connection, cid: str) -> dict:
    row = dict(c.execute("SELECT * FROM calls WHERE id = ?", (cid,)).fetchone())
    for k in ("asked", "heard", "decision"):
        row[k] = json.loads(row[k]) if row[k] else None
    row["asked"] = row["asked"] or []
    return row


def _decide(heard: dict) -> dict:
    r = heard["reading"]
    today = date.today()
    return rules.adjudicate(r, sample.contract(r["contract"], today), admin.find(r["contract"], r["repair_order"]), today)


def _save(c: sqlite3.Connection, cid: str, step: str, **values) -> None:
    global changed
    changed = time.monotonic()
    values = {k: json.dumps(v) if isinstance(v, dict | list) else v for k, v in values.items()}
    if values:
        c.execute(f"UPDATE calls SET {', '.join(f'{k} = ?' for k in values)} WHERE id = ?", (*values.values(), cid))
    c.execute("INSERT INTO steps (call_id, text) VALUES (?, ?)", (cid, step))


def view(c: sqlite3.Connection, cid: str) -> dict:
    row, call = _load(c, cid), CALLS[cid]
    # Once a step has been taken, the decision it was based on stays as it was.
    decision = row["decision"] or (_decide(row["heard"]) if row["heard"] else None)
    contract = sample.contract(call["contract"], date.today())
    return {"id": cid, "title": call["title"], "status": row["status"], "number": row["number"],
            "transcript": sample.transcript(call, row["asked"]), "contract": contract, "decision": decision,
            "reading": row["heard"] and row["heard"]["reading"],
            "heard_by": row["heard"] and {k: row["heard"][k] for k in ("source", "label", "note")},
            "say": rules.say(row["status"], decision, row["number"]) if decision else "",
            "steps": [r["text"] for r in c.execute("SELECT text FROM steps WHERE call_id = ? ORDER BY id", (cid,))]}


def state() -> dict:
    with LOCK, closing(_db()) as c:
        return {"calls": [view(c, i) for i in CALLS], "administrator": admin.all_rows(), "clauses": rules.CLAUSES}


def _listen(cid: str, asked: list[str], was: list[str], step: str) -> None:
    heard = reader.read(sample.transcript(CALLS[cid], asked))
    with LOCK, closing(_db()) as c:
        now = _load(c, cid)
        if now["status"] != "open" or now["asked"] != was:
            raise Refused("Another visitor moved this call on. The page now shows where it stands.")
        _save(c, cid, f"{step} ({heard['label']}).", heard=heard, asked=asked)


def read(cid: str) -> None:
    with closing(_db()) as c:
        row = _load(c, cid)
    if row["status"] != "open":
        raise Refused("This call has already moved on. The page now shows where it stands.")
    _listen(cid, row["asked"], row["asked"], "Read the call")


def ask(cid: str) -> None:
    with LOCK, closing(_db()) as c:
        row = _load(c, cid)
        if row["status"] != "open" or not row["heard"]:
            raise Refused("Read the call first" if row["status"] == "open" else "This call is no longer open")
        missing = _decide(row["heard"])["missing"]
    fields = [f for f in missing if f in CALLS[cid]["replies"] and f not in row["asked"]]
    if not fields:
        raise Refused("There is nothing left to ask the shop")
    _listen(cid, row["asked"] + fields, row["asked"], f"Asked the shop for: {', '.join(fields)}. Read the answer")


def finish(cid: str, fault: str) -> None:
    with LOCK, closing(_db()) as c:
        row = _load(c, cid)
        if row["status"] == "unknown":
            raise Refused("The last write has no answer yet. Look it up before sending anything again.")
        if row["status"] != "open" or not row["heard"]:
            raise Refused("Read the call first" if row["status"] == "open" else "This call is already closed")
        d = _decide(row["heard"])
        if d["outcome"] == "ask":
            raise Refused("The shop has not given everything the decision needs")
        for other in c.execute("SELECT decision FROM calls WHERE status = 'unknown' AND id <> ?", (cid,)).fetchall():
            o = json.loads(other["decision"])
            if (o["contract"], o["repair_order"]) == (d["contract"], d["repair_order"]):
                raise Refused("Another call for this repair order has a write without an answer. Settle that one first.")
        if d["outcome"] != "authorize":
            status = CLOSED_AS[d["outcome"]]
            _save(c, cid, f"Closed as {status}. {d['reason']}", status=status, decision=d, number=d["existing"])
            return
        # Saved before the write goes out, so a crash in between also ends in a lookup and never in a blind retry.
        _save(c, cid, f"Sent the authorization for {rules.money(d['total'])}.", status="unknown", decision=d)
        _write(c, cid, d, fault)


def _parts(d: dict) -> list[str]:
    return [x["part"] for x in d["lines"] if x["status"] == "approved"]


def _write(c: sqlite3.Connection, cid: str, d: dict, fault: str) -> None:
    try:
        number = admin.create(d["contract"], d["repair_order"], _parts(d), d["total"], fault)
    except admin.NoReply:
        _save(c, cid, "No reply from the administrator's system. It may or may not have saved the authorization.")
        raise
    _save(c, cid, f"The administrator's system confirmed {number}.", status="authorized", number=number)


def recover(cid: str) -> None:
    with LOCK, closing(_db()) as c:
        row = _load(c, cid)
        if row["status"] != "unknown":
            raise Refused("No write is waiting for an answer on this call")
        d = row["decision"]
        found = admin.find(d["contract"], d["repair_order"])
        looked = f"Looked up contract {d['contract']}, repair order {d['repair_order']}:"
        if not found:
            _save(c, cid, f"{looked} nothing saved. Sent the authorization once more.")
            _write(c, cid, d, "none")
        elif len(found) == 1 and (found[0]["total"], found[0]["parts"]) == (d["total"], _parts(d)):
            _save(c, cid, f"{looked} found {found[0]['number']} for the same parts and amount. Nothing sent again.",
                  status="authorized", number=found[0]["number"])
        else:
            _save(c, cid, f"{looked} what is saved does not match this decision. Sent to an adjudicator.",
                  status="referred")
