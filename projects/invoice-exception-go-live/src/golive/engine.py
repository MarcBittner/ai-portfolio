"""Retrieve the contract clause, read the supplier note, check the numbers, propose an action."""

from golive import data, readers

INTENT_CLAUSE = {
    "price_change": "C-2.1", "partial_delivery": "C-3.4", "freight": "C-4.2",
    "duplicate": "C-5.1", "bank_change": "C-7.3", "unclear": "C-9.0",
}


def retrieve(intent: str) -> dict:
    cid = INTENT_CLAUSE[intent]
    title, text = data.CLAUSES[cid]
    return {"id": cid, "title": title, "text": text}


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def decide(c: dict, intent: str) -> dict:
    """Payment rules. The reader's intent selects the clause; amounts come from the records only."""
    agreed = c["amended_price"] or c["po_price"]
    qty = min(c["billed"], c["received"])
    pay = qty * min(c["price"], agreed)
    checks = [
        f"billed {c['billed']} at {money(c['price'])}, order price {money(c['po_price'])}",
        f"goods receipt {c['received']} of {c['ordered']} ordered",
        "signed amendment on file" if c["amended_price"] else "no amendment on file",
    ]
    action, person = "pay", ""
    if c["paid_before"]:
        action, pay = "reject", 0
        checks.append("same order and amount already paid")
    elif intent == "bank_change":
        action, pay, person = "hold", 0, "bank details change needs a call-back"
    elif intent == "unclear":
        action, pay, person = "hold", 0, "reason for the mismatch is not established"
    else:
        if c["freight"]:
            allowed = min(c["freight"], c["freight_cap"])
            pay += allowed
            checks.append(f"freight {money(c['freight'])}, cap {money(c['freight_cap'])}")
            if c["freight"] > c["freight_cap"]:
                action, person = "short_pay", "freight above the cap"
        if c["price"] > agreed:
            action, person = "short_pay", "price above what the contract allows"
        elif c["billed"] > qty:
            action = "short_pay"
    if not person and pay > data.AUTO_LIMIT_CENTS:
        person = f"amount above the {money(data.AUTO_LIMIT_CENTS)} automatic limit"
    return {"action": action, "pay_cents": pay, "needs_person": person, "checks": checks}


def run(c: dict, config: dict) -> dict:
    reading = readers.read(c["note"], config)
    result = decide(c, reading["intent"])
    return {**result, "intent": reading["intent"], "clause": retrieve(reading["intent"]), "reader": reading}
