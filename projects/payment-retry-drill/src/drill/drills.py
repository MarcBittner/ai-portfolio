"""Five things that go wrong with a sale, and the review comment each failure earns."""
from __future__ import annotations

from .sale import CARD, SAFEGUARDS, Answer, Register, finish, money

CENTS = 4250
KEY = "order-1042"


def _double_tap(r: Register) -> Answer:
    first = r.sale(KEY, CENTS)
    r.trace.append("Cashier taps Charge.")
    try:
        next(first)
    except StopIteration as done:
        return done.value
    r.trace.append("Cashier taps again before the first call returns.")
    finish(r.sale(KEY, CENTS))
    return finish(first)


def _lost_reply(r: Register) -> Answer:
    r.processor.faults = ["lost_reply"]
    r.trace.append("The processor approves, but its reply is lost.")
    finish(r.sale(KEY, CENTS))
    r.trace.append("The till retries with the same key.")
    return finish(r.sale(KEY, CENTS))


def _outage(r: Register) -> Answer:
    r.processor.faults = ["down"]
    r.trace.append("The processor is down for the first try.")
    finish(r.sale(KEY, CENTS))
    r.trace.append("It comes back and the till retries.")
    return finish(r.sale(KEY, CENTS))


def _new_amount(r: Register) -> Answer:
    finish(r.sale(KEY, CENTS))
    r.trace.append(f"The cart changes to {money(CENTS * 2)} but the till reuses the key.")
    return finish(r.sale(KEY, CENTS * 2))


def _card_in_logs(r: Register) -> Answer:
    r.trace.append("One ordinary sale, then someone reads the log.")
    return finish(r.sale(KEY, CENTS))


def _money_rule(r: Register, last: Answer) -> str:
    charges, ledger = r.processor.charges, r.ledger()
    if len(charges) != 1:
        return f"Customer charged {len(charges)} times for one order."
    if len(ledger) != 1:
        return f"Customer charged once, but the ledger has {len(ledger)} entries."
    if last.status != "approved":
        return "The money moved and the till still does not know."
    return ""


def _amount_rule(r: Register, last: Answer) -> str:
    if last.status == "approved":
        return f"Till was told the new sale went through; only {money(r.processor.charges[0]['cents'])} was taken."
    return ""


def _log_rule(r: Register, last: Answer) -> str:
    return "The full card number is in the log." if any(CARD in line for line in r.log) else ""


DRILLS = [
    ("double_tap", "Two taps on Charge", _double_tap, _money_rule,
     "Write the key under a unique constraint before the processor call. A read followed by a write lets both requests through."),
    ("lost_reply", "Approved, but the reply is lost", _lost_reply, _money_rule,
     "A timeout is not a decline. Keep the sale open, send our key to the processor, and ask what it did before charging again."),
    ("outage", "Processor down, then back", _outage, _money_rule,
     "An unfinished sale must be able to finish. A retry that only answers 'in progress' leaves the customer unable to pay."),
    ("new_amount", "Same key, different amount", _new_amount, _amount_rule,
     "Store what the key was used for and refuse a mismatch. Do not return an old receipt for a new total."),
    ("card_in_logs", "What the log keeps", _card_in_logs, _log_rule,
     "Card numbers never reach a log. This is a PCI DSS requirement, so it is in the definition of done, not a follow-up."),
]


def run(on: set[str]) -> dict:
    unknown = on - SAFEGUARDS.keys()
    if unknown:
        raise ValueError(f"unknown safeguard: {', '.join(sorted(unknown))}")
    results = []
    for ident, title, play, rule, comment in DRILLS:
        r = Register(frozenset(on))
        fault = rule(r, play(r))
        results.append({
            "id": ident, "title": title, "passed": not fault, "found": fault or "Held.",
            "comment": comment if fault else "",
            "trace": r.trace,
            "charges": [c["cents"] for c in r.processor.charges],
            "ledger": [e["cents"] for e in r.ledger()],
            "log": r.log,
        })
    failed = sum(not x["passed"] for x in results)
    return {"results": results, "failed": failed, "total": len(results),
            "verdict": "Blocked: do not merge" if failed else "Ready to merge"}
