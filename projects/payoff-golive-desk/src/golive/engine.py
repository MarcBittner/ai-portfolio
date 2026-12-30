"""A made-up payoff API and a made-up customer's integration against it. Money is integer cents."""
from datetime import date

CUSTOMER = "Larkspur Budget"
TODAY = date(2027, 1, 4)

DEBTS = {
    "debt_card": {"label": "Card", "balance": 184_250, "statement": 162_000},
    "debt_auto": {"label": "Auto loan", "balance": 940_000, "statement": 41_200},
    "debt_store": {"label": "Store card", "balance": 62_900, "statement": 55_000},
    "debt_student": {"label": "Student loan", "balance": 1_210_000, "statement": 23_800},
}

OPTIONS = {
    "allow_partial": "Partial amounts: pay less than the full balance",
    "statement_mode": "amount_mode=statement: pay the last statement balance",
    "allow_schedule": "send_on: send on a chosen date, up to 60 days ahead",
    "echo_reference": "reference: your own id comes back on every webhook",
}

NEEDS = {
    "allow_partial": "Users pay $250 toward the auto loan",
    "statement_mode": "Users clear the store card's statement balance",
    "allow_schedule": "Users pay the student loan on payday, 8 January",
    "echo_reference": "Support finds a payment by Larkspur's own order number",
}

HANDLING = {
    "idempotency_key": "Send the same Idempotency-Key when retrying",
    "dedupe_events": "Ignore a webhook whose event id was already handled",
    "forward_only": "Never move a payment's status backwards",
    "handle_returns": "Put the debt back when a payment is returned",
}


class FieldError(Exception):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field, self.message = field, message


def money(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) / 100:,.2f}"


def price(config: dict, req: dict) -> dict:
    """Validate one payoff request against this customer's options and fill in the amount."""
    debt = DEBTS.get(req.get("debt_id"))
    if not debt:
        raise FieldError("debt_id", "no such debt")
    mode = req.get("amount_mode") or "amount"
    amount = req.get("amount")
    if mode == "statement":
        if not config.get("statement_mode"):
            raise FieldError("amount_mode", "statement is not switched on for this customer")
        if amount is not None:
            raise FieldError("amount", "leave amount out when amount_mode is statement")
        amount = debt["statement"]
    elif mode != "amount":
        raise FieldError("amount_mode", "must be amount or statement")
    if amount is None:
        raise FieldError("amount", "is required")
    if not 0 < amount <= debt["balance"]:
        raise FieldError("amount", f"must be from 1 to {debt['balance']} cents")
    if mode == "amount" and amount < debt["balance"] and not config.get("allow_partial"):
        raise FieldError("amount", "must equal the full balance unless partial amounts are switched on")
    send_on = req.get("send_on")
    if send_on is not None:
        if not config.get("allow_schedule"):
            raise FieldError("send_on", "scheduling is not switched on for this customer")
        if not 0 <= (send_on - TODAY).days <= 60:
            raise FieldError("send_on", f"must be from {TODAY} to 60 days later")
    if req.get("reference") is not None and not config.get("echo_reference"):
        raise FieldError("reference", "references are not switched on for this customer")
    return {
        "debt_id": req["debt_id"],
        "amount": amount,
        "send_on": str(send_on or TODAY),
        "reference": req.get("reference"),
    }


def plan(config: dict) -> list[dict]:
    """The four payoffs the customer wants to make at launch."""
    return [
        {"debt_id": "debt_card", "amount": DEBTS["debt_card"]["balance"], "reference": "LB-1001"},
        {"debt_id": "debt_auto", "amount": 25_000, "reference": "LB-1002"},
        {"debt_id": "debt_store", "amount_mode": "statement", "reference": "LB-1003"},
        {"debt_id": "debt_student", "amount": DEBTS["debt_student"]["balance"], "send_on": date(2027, 1, 8),
         "reference": "LB-1004"},
    ]


RANK = {"pending": 0, "sent": 1, "posted": 2, "returned": 3}


def run(config: dict, handling: dict) -> dict:
    """Replay launch week: a lost response, a repeated webhook, a late one and a returned payment."""
    log: list[dict] = []
    payments: list[dict] = []
    keys: dict[str, dict] = {}
    rejected: dict[str, str] = {}

    def note(kind: str, text: str, bad: bool = False):
        log.append({"kind": kind, "text": text, "bad": bad})

    def create(req: dict, key: str | None) -> dict:
        if key and key in keys:
            note("api", f"Same Idempotency-Key {key}: the API returns {keys[key]['id']}, no second payment")
            return keys[key]
        priced = price(config, req)
        pay = {"id": f"pay_{len(payments) + 1}", **priced}
        payments.append(pay)
        if key:
            keys[key] = pay
        note("api", f"Created {pay['id']}: {money(pay['amount'])} to the {DEBTS[pay['debt_id']]['label'].lower()}")
        return pay

    for n, req in enumerate(plan(config), 1):
        # A field the API does not offer this customer is refused, so the payoff never happens.
        key = f"lb-{n}" if handling.get("idempotency_key") else None
        wanted = dict(req)
        if not config.get("echo_reference"):
            wanted.pop("reference")
        try:
            first = create(wanted, key)
        except FieldError as err:
            rejected[req["debt_id"]] = f"{err.field}: {err.message}"
            note("api", f"422 on the {DEBTS[req['debt_id']]['label'].lower()}. {err.field}: {err.message}", True)
            continue
        if n == 1:
            note("net", f"The answer for {first['id']} is lost; Larkspur's app times out and retries")
            again = create(wanted, key)
            if again["id"] != first["id"]:
                note("net", f"The card is now paid twice ({first['id']} and {again['id']})", True)

    status: dict[str, str] = {}
    owed = {d: v["balance"] for d, v in DEBTS.items()}
    seen: set[str] = set()
    faults = {"repeat": False, "late": False, "return": False}

    def hook(pay: dict, state: str):
        event = f"{pay['id']}_{state}"
        label = f"{pay['id']} {state}" + (f" ({pay['reference']})" if pay.get("reference") else "")
        again = event in seen
        if again and handling.get("dedupe_events"):
            note("hook", f"Webhook {label} again: already handled, ignored")
            return
        seen.add(event)
        before = status.get(pay["id"], "pending")
        backwards = RANK[state] < RANK[before]
        if backwards and handling.get("forward_only"):
            note("hook", f"Late webhook {label}: kept at {before}")
            return
        status[pay["id"]] = state
        if state == "posted":
            owed[pay["debt_id"]] -= pay["amount"]
            faults["repeat"] |= again
        if state == "returned":
            if handling.get("handle_returns"):
                owed[pay["debt_id"]] += pay["amount"]
            else:
                faults["return"] = True
        faults["late"] |= backwards
        note("hook", f"Webhook {label}" + (" again, counted a second time" if again else ""), again or backwards)

    # The first payment's webhook arrives twice, the second's arrive out of order, the last one is returned.
    late = payments[1] if len(payments) > 1 else payments[0]
    for pay in payments:
        if pay is late and pay is not payments[0]:
            hook(pay, "posted")
            hook(pay, "sent")
        else:
            hook(pay, "sent")
            hook(pay, "posted")
        if pay is payments[0]:
            hook(pay, "posted")
            if pay is late:
                hook(pay, "sent")
    returned = payments[-1]
    note("net", f"The lender sends {returned['id']} back: the account number did not match")
    hook(returned, "returned")

    # The creditor's file is the truth: every payment the API made, less the returned one.
    truth = {d: v["balance"] for d, v in DEBTS.items()}
    for pay in payments[:-1]:
        truth[pay["debt_id"]] -= pay["amount"]
    ledger = [
        {"debt": v["label"], "app": money(owed[d]), "creditor": money(truth[d]), "diff": money(owed[d] - truth[d]),
         "ok": owed[d] == truth[d]}
        for d, v in DEBTS.items()
    ]
    return {
        "log": log,
        "ledger": ledger,
        "payments": payments,
        "rejected": rejected,
        "faults": faults,
    }
