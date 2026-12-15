"""Reconcile the ledger against a simulated processor statement. A gap is repaired by posting an
adjusting entry that cites the statement line; no existing entry is ever edited."""

from __future__ import annotations

from datetime import datetime

from pocketsuite_demo.engine import DEMO_NOW, Engine, EngineError

ORDER = {"charge": 0, "refund": 1, "dispute": 2}


def _ledger_legs(e: Engine) -> set[tuple[str, str]]:
    rows = e.rows("SELECT ref, leg FROM journal WHERE leg IN ('charge','refund','dispute')")
    return {(r["ref"], r["leg"]) for r in rows}


def reconcile(e: Engine) -> dict:
    with e.lock:
        statement = e.rows("SELECT * FROM statement ORDER BY id")
        have = _ledger_legs(e)
        on_statement = {(s["processor_ref"], s["type"]) for s in statement}
        gaps = []
        for s in statement:
            if (s["processor_ref"], s["type"]) not in have:
                pay = e._payment_by_ref(s["processor_ref"])
                gaps.append({
                    "line_id": s["id"],
                    "processor_ref": s["processor_ref"],
                    "type": s["type"],
                    "amount_cents": s["amount_cents"],
                    "issue": "on statement, missing from ledger",
                    "payment_status": pay["status"] if pay else None,
                    "repair": f"post an adjusting {s['type']} entry citing statement line {s['id']}",
                })
        extra = [{"processor_ref": r, "type": t, "issue": "in ledger, not on statement"}
                 for r, t in sorted(have - on_statement)]
        sign = {"charge": 1, "refund": -1, "dispute": -1}
        stmt_net = sum(sign[s["type"]] * s["amount_cents"] for s in statement)
        ledger_net = e.balances()["clearing"]
        return {
            "statement_lines": len(statement),
            "statement_net_cents": stmt_net,
            "ledger_clearing_cents": ledger_net,
            "difference_cents": stmt_net - ledger_net,
            "gaps": gaps,
            "unexpected": extra,
            "clean": not gaps and not extra and stmt_net == ledger_net,
            "trial_balance": e.trial_balance(),
        }


def repair(e: Engine, now: datetime = DEMO_NOW) -> dict:
    with e.lock:
        before = reconcile(e)
        posted = []
        for g in sorted(before["gaps"], key=lambda g: (g["line_id"], ORDER[g["type"]])):
            pay = e._payment_by_ref(g["processor_ref"])
            if not pay:
                continue
            if g["type"] != "charge" and pay["status"] != "succeeded":
                continue
            memo = (f"reconciliation: statement line {g['line_id']} shows {g['type']} "
                    f"{g['processor_ref']} with no ledger entry")
            e.apply_leg(pay, g["type"], "adjustment", memo, now)
            posted.append({"line_id": g["line_id"], "type": g["type"], "processor_ref": g["processor_ref"],
                           "amount_cents": g["amount_cents"]})
        e.db.commit()
        return {"adjustments": posted, "after": reconcile(e)}


def late_webhook(e: Engine, ref: str, now: datetime = DEMO_NOW) -> dict:
    pay = e._payment_by_ref(ref)
    if not pay:
        raise EngineError(404, "unknown_charge")
    evt = {"id": f"evt_{ref}_charge", "type": "payment.succeeded", "processor_ref": ref,
           "amount_cents": pay["amount_cents"]}
    return {"delivery": e.deliver_signed(evt, now), "trial_balance": e.trial_balance()}
