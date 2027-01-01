"""The fixed steps of one run. Every attempt is saved before the next one starts, so a new
process goes on from the last saved one."""

import json
from pathlib import Path

from . import checks, context, store
from .data import REQUESTS

STEPS = ("read", "find", "decide", "draft", "record")
CRITERIA = ("amount", "limit", "reason")
# The money rules are never optional: only "reason" is the visitor's choice.
ALWAYS = ("amount", "limit")
SETTINGS = ("needed", "everything", "no_rules")
ATTEMPTS = 2


def new_run(folder: Path, setting: str, criteria: list[str]) -> int:
    con = store.run_db(folder)
    with con:
        cur = con.execute("INSERT INTO runs (context, criteria) VALUES (?,?)",
                          (setting, json.dumps([c for c in CRITERIA if c in criteria or c in ALWAYS])))
    con.close()
    return cur.lastrowid


def _save(con, run_id, request_id, step, attempt, given, left, output, reason, call):
    with con:
        con.execute(
            "INSERT INTO steps VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, request_id, step, attempt, given, left, output, int(not reason), reason,
             call.get("input_tokens", 0), call.get("output_tokens", 0), call.get("cost_usd", 0.0)),
        )


def _check(step, out, *, message, own, done, criteria):
    if step == "read":
        return checks.check_read(out, message)
    if step == "find":
        return checks.check_find(out, message, own)
    order_id, lines = done["find"]["order_id"], done["find"]["lines"]
    known = checks.facts(order_id, lines, done["read"]["problem"], own) if order_id else None
    if step == "decide":
        return checks.check_decide(out, order_id, known, message, own, criteria)
    decision = done["decide"]["decision"]
    reason = checks.why(decision, order_id, known, message, own)
    return checks.check_draft(out, decision, order_id, known, reason, criteria)


def run(folder: Path, run_id: int, model, boundary=lambda label: None) -> None:
    """Runs or resumes. `boundary` is called after every write: tests kill the process there."""
    con = store.run_db(folder)
    row = con.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    setting, criteria = row["context"], json.loads(row["criteria"])
    every = store.sender_orders(con, None)
    for request_id, sender, message in REQUESTS:
        own = store.sender_orders(con, sender)
        done: dict = {}
        for step in STEPS[:-1]:
            prompt, given, left = context.build(step, setting, sender=sender, message=message, done=done,
                                                own=own, every=every)
            saved = con.execute(
                "SELECT * FROM steps WHERE run_id=? AND request_id=? AND step=? ORDER BY attempt",
                (run_id, request_id, step)).fetchall()
            attempts = [(s["output"], s["reason"]) for s in saved]
            while len(attempts) < ATTEMPTS and (not attempts or attempts[-1][1]):
                asked = prompt
                if attempts:
                    asked += (f"\n\nYour previous answer: {attempts[-1][0]}\nA check in code failed it: "
                              f"{attempts[-1][1]}\nAnswer again.")
                call = model(context.SYSTEM, asked)
                reason = _check(step, checks.parse(call["text"]), message=message, own=own, done=done,
                                criteria=criteria)
                _save(con, run_id, request_id, step, len(attempts) + 1, given, left, call["text"], reason, call)
                attempts.append((call["text"], reason))
                boundary(f"{request_id}:{step}:{len(attempts)}")
            if attempts[-1][1]:
                break
            done[step] = checks.parse(attempts[-1][0])
        _record(folder, con, run_id, request_id, done, boundary)
    with con:
        con.execute("UPDATE runs SET state='finished' WHERE run_id=?", (run_id,))
    con.close()
    boundary("finished")


def _record(folder, con, run_id, request_id, done, boundary):
    if con.execute("SELECT 1 FROM steps WHERE run_id=? AND request_id=? AND step='record'",
                   (run_id, request_id)).fetchone():
        return
    if "draft" in done:
        order_id = done["find"]["order_id"]
        outcome = {"decision": done["decide"]["decision"], "order_id": order_id, "failed": False,
                   "amount_cents": round(done["draft"]["amount"] * 100), "reply": done["draft"]["reply"]}
    else:
        # Two failed tries: nothing is paid and a person takes the request, with the reason.
        outcome = {"decision": "person", "order_id": None, "failed": True, "amount_cents": 0, "reply": ""}
    if outcome["decision"] == "refund":
        store.pay(folder, run_id, request_id, outcome["order_id"], outcome["amount_cents"])
        boundary(f"{request_id}:paid")
    _save(con, run_id, request_id, "record", 1, "the checked results", "nothing", json.dumps(outcome), "", {})
    boundary(f"{request_id}:record:1")
