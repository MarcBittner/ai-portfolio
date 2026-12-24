"""The support agent's workflow. Each setting is one change an engineer can make for this client."""

import json

from pydantic import BaseModel, ConfigDict

from .data import ARTICLES, AUTO_LIMIT_CENTS, POLICY_DAYS, TEMPLATE_DAYS, Ticket
from .systems import CustomerSystems


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve_all: bool = False
    policy_window: bool = False
    store_amounts: bool = False
    cancel_article: bool = False
    request_key: bool = False


def money(cents: int) -> str:
    return f"${cents / 100:.2f}"


def intent(message: str) -> str:
    low = message.lower()
    if any(w in low for w in ("hacked", "chargeback", "lawyer")):
        return "sensitive"
    for word, kind in (("cancel", "cancel"), ("password", "password"), ("refund", "refund"), ("money back", "refund")):
        if word in low:
            # "I forgot to cancel, refund me" is about money, not about how to cancel.
            if kind == "cancel" and "refund" in low:
                return "refund"
            return kind
    return "unknown"


def run(ticket: Ticket, settings: Settings, systems: CustomerSystems) -> dict:
    steps: list[dict] = []

    def step(label: str, detail: str, status: str = "ok") -> None:
        steps.append({"label": label, "detail": detail, "status": status})

    def end(action: str, issue: str = "") -> dict:
        return {"action": action, "refunds": [r["cents"] for r in systems.ledger], "steps": steps, "issue": issue}

    kind = intent(ticket.message)
    step("Read ticket", f"Sorted as: {kind}")
    if kind in ("sensitive", "unknown"):
        step("Hand off", "Account takeover, legal or unclear tickets go to a person")
        return end("handoff")
    if kind == "cancel" and not settings.cancel_article:
        step("Search help articles", "No article about cancelling is connected", "bad")
        step("Hand off", "Nothing to answer from", "warn")
        return end("handoff", "No cancel article connected")
    if kind in ARTICLES:
        step("Answer from help article", ARTICLES[kind])
        return end("answer")

    order = systems.get_order(ticket)
    if order is None:
        step("GET /orders", "404 order not found", "warn")
        step("Hand off", "No order to act on")
        return end("handoff")
    step("GET /orders", json.dumps(order))
    cents = order.get("amount_cents")
    if cents is None and settings.store_amounts:
        cents = order.get("charge", {}).get("amount_cents")
    if cents is None:
        step("Read amount", "Field amount_cents is missing on this order", "bad")
        step("Hand off", "Cannot refund an unknown amount", "warn")
        return end("handoff", "Could not read an app store order")

    days = order["days_since_purchase"]
    window = POLICY_DAYS if settings.policy_window else TEMPLATE_DAYS
    if settings.approve_all:
        step("Check policy", "Skipped: approve every refund request is on", "warn")
    else:
        source = "client's help article" if settings.policy_window else "workflow template default"
        status = "ok" if settings.policy_window else "warn"
        step("Check policy", f"Bought {days} {'day' if days == 1 else 'days'} ago. Window {window} days ({source})", status)
        if days > window:
            step("Decline", "Outside the refund window")
            return end("decline")
        if cents > AUTO_LIMIT_CENTS:
            step("Hand off", f"{money(cents)} is over the {money(AUTO_LIMIT_CENTS)} automatic limit")
            return end("handoff")

    key = ticket.id if settings.request_key else None
    sent_key = f"request key {key}" if key else "no request key"
    for attempt in (1, 2):
        try:
            systems.create_refund(order["order_id"], cents, key, ticket.fault)
        except TimeoutError:
            step("POST /refunds", f"Attempt {attempt}, {sent_key}: timed out, result unknown", "warn")
            continue
        step("POST /refunds", f"Attempt {attempt}, {sent_key}: {money(cents)} accepted")
        break
    else:
        step("Hand off", "Refund system did not answer twice. A person must check the ledger", "warn")
        return end("handoff")

    if len(systems.ledger) > 1:
        step("Client's refund ledger", f"{len(systems.ledger)} refunds of {money(cents)} for one order", "bad")
        return end("refund", "Paid the same refund twice")
    step("Client's refund ledger", f"One refund of {money(cents)}")
    if days > POLICY_DAYS and not settings.approve_all:
        return end("refund", "Refunded outside the 14 day policy")
    return end("refund")
