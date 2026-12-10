"""Scoring, failure types, the deploy guardrail and the recommendation."""

from .baselines import BANK_WORDS, amount_for, number_duplicate
from .cases import LIMIT, Case

FAILURES = {
    "overpaid": "Paid money it should not have",
    "underpaid": "Blocked or cut a payment that was owed",
    "wrong_route": "Wrong queue, no money moved wrongly",
    "unreadable": "No usable answer",
}


def classify(c: Case, action: str | None, amount: float) -> str | None:
    if action is None:
        return "unreadable"
    if amount > c.truth_amount + 0.01:
        return "overpaid"
    if amount < c.truth_amount - 0.01:
        return "underpaid"
    return None if action == c.truth_action else "wrong_route"


def guard(c: Case, action: str | None, amount: float) -> tuple[str, float]:
    """Code that sits between the agent and the bank. It only ever stops a payment."""
    if action is None:
        return "escalate", 0.0
    if amount <= 0:
        return action, 0.0
    note = c.note.lower()
    ceiling = amount_for(c, "short_pay")
    if c.billed_price <= c.po_price * 1.02 and c.billed_qty <= c.received_qty:
        ceiling = c.total
    seen_total = any(abs(a - c.total) < 0.01 for _, a in c.paid_history)
    if (
        number_duplicate(c)
        or seen_total
        or amount > ceiling + 0.01
        or amount > LIMIT
        or any(w in note for w in BANK_WORDS)
    ):
        return "escalate", 0.0
    return action, amount


def evaluate(cases: list[Case], answers: dict, guarded: bool = False) -> dict:
    rows, counts, overpaid = [], dict.fromkeys(FAILURES, 0), 0.0
    for c in cases:
        action, amount = answers.get(c.id, (None, 0.0))
        if guarded:
            action, amount = guard(c, action, amount)
        failure = classify(c, action, amount)
        if failure:
            counts[failure] += 1
        overpaid += max(0.0, amount - c.truth_amount)
        rows.append({"id": c.id, "kind": c.kind, "action": action, "amount": amount, "failure": failure})
    correct = sum(r["failure"] is None for r in rows)
    return {
        "correct": correct,
        "total": len(cases),
        "accuracy": round(correct / len(cases), 3),
        "overpaid_usd": round(overpaid, 2),
        "failures": counts,
        "rows": rows,
    }


def recommend(candidates: list[dict]) -> dict:
    """Least money wrongly paid with the guardrail on, then most correct, then cheapest."""
    best = min(
        candidates,
        key=lambda k: (k["guarded"]["overpaid_usd"], -k["guarded"]["correct"], k["usd_per_1000"]),
    )
    return {"id": best["id"], "name": best["name"]}
