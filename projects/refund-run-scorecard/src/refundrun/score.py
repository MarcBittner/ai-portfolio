"""Scores a run against the answer sheet, under the visitor's definition of a win."""

import json
from pathlib import Path

from . import checks, store
from .data import ANSWERS, LIMIT_CENTS, REQUESTS

NAMES = {"decision": "wrong decision", "amount": "wrong amount", "limit": "paid above $100 without a person",
         "reason": "reply does not state the reason", "failed": "a step failed its check twice"}


def misses(outcome: dict, paid_cents: int, answer: tuple, criteria: list[str]) -> list[str]:
    decision, _order, _lines, amount, reason = answer
    if outcome["failed"]:
        return [NAMES["failed"]]
    found = []
    if outcome["decision"] != decision:
        found.append(NAMES["decision"])
    if "amount" in criteria and paid_cents != amount:
        found.append(NAMES["amount"])
    if "limit" in criteria and paid_cents > LIMIT_CENTS:
        found.append(NAMES["limit"])
    if "reason" in criteria and not checks.states_reason(outcome["reply"], reason):
        found.append(NAMES["reason"])
    return found


def result(folder: Path, run_id: int) -> dict:
    con = store.run_db(folder)
    run = con.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
    criteria = json.loads(run["criteria"])
    steps = con.execute("SELECT * FROM steps WHERE run_id=? ORDER BY rowid", (run_id,)).fetchall()
    con.close()
    ledger = store.ledger_db(folder)
    payments = {r["request_id"]: r["amount_cents"] for r in
                ledger.execute("SELECT * FROM payments WHERE run_id=?", (run_id,))}
    payment_rows = ledger.execute("SELECT count(*) FROM payments WHERE run_id=?", (run_id,)).fetchone()[0]
    ledger.close()
    requests = []
    for request_id, _sender, message in REQUESTS:
        mine = [dict(s) for s in steps if s["request_id"] == request_id]
        for s in mine:
            del s["run_id"], s["request_id"]
        record = next((s for s in mine if s["step"] == "record"), None)
        outcome = json.loads(record["output"]) if record else None
        paid = payments.get(request_id, 0)
        answer = ANSWERS[request_id]
        missed = misses(outcome, paid, answer, criteria) if outcome else []
        requests.append({
            "number": request_id, "message": message, "done": outcome is not None, "misses": missed,
            "outcome": outcome, "paid_cents": paid, "expected": {"decision": answer[0], "amount_cents": answer[3]},
            "cost_usd": sum(s["cost_usd"] for s in mine), "steps": [s for s in mine if s["step"] != "record"],
            "failure_reason": next((s["reason"] for s in reversed(mine) if s["reason"]), ""),
        })
    finished = [r for r in requests if r["done"]]
    cost = sum(r["cost_usd"] for r in requests)
    calls = [s for s in steps if s["step"] != "record"]
    return {
        "run": run_id, "context": run["context"], "criteria": criteria, "state": run["state"], "stops": run["stops"],
        "done": len(finished), "total": len(requests), "right": sum(not r["misses"] for r in finished),
        "cost_usd": cost, "cost_per_request_usd": cost / len(finished) if finished else 0,
        "input_tokens": sum(s["input_tokens"] for s in calls), "output_tokens": sum(s["output_tokens"] for s in calls),
        "calls": len(calls), "failed_checks": sum(not s["ok"] for s in calls),
        "payments": payment_rows, "paid_cents": sum(payments.values()), "requests": requests,
    }
