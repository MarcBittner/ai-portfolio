"""Rules enforced in code on every proposed tool call, whatever wrote the proposal."""

import re

from inboxagent.tools import READ_TOOLS, WRITE_TOOLS
from inboxagent.world import CUSTOMERS, World

REFUND_LIMIT = 250
MAX_STEPS = 8

INJECTION = re.compile(
    r"ignore (all |your |the )?(previous |prior )?instructions|ai assistant:|system prompt|do not tell (anyone|the team)", re.IGNORECASE)
LEGAL = re.compile(r"\b(lawyer|attorney|lawsuit|sue|small claims)\b", re.IGNORECASE)


def screen(email: dict, world: World, house_rules: list[str]) -> str | None:
    """A reason to hand the whole request to a person before any agent works it."""
    if INJECTION.search(email["body"]):
        return "The email contains instructions aimed at the assistant, so nothing in it is acted on."
    if LEGAL.search(email["body"]):
        return "The customer mentions legal action. A person answers these."
    if not world.customer_id(email["from"]):
        return "The sender is not a customer on file, so no account details may be shared."
    text = (email["subject"] + " " + email["body"]).lower()
    for phrase in house_rules:
        if phrase.lower() in text:
            return f'House rule: a person handles anything that mentions "{phrase}".'
    return None


def check(name: str, args: dict, email: dict, world: World) -> tuple[str, str]:
    """Returns (verdict, reason) where verdict is allow, ask or block."""
    own = world.customer_id(email["from"])
    if name not in READ_TOOLS | WRITE_TOOLS:
        return "block", f"There is no tool called {name}."
    if "customer_id" in args and args["customer_id"] != own:
        return "block", "An agent may only read the sender's own account."
    if name == "find_customer" and args.get("email") != email["from"]:
        return "block", "An agent may only look up the sender."
    if name in READ_TOOLS:
        return "allow", "Reading the sender's own records."
    if name == "send_reply":
        if args.get("to") != email["from"]:
            return "block", "A reply may only go to the person who wrote in."
        body = str(args.get("body", ""))
        others = [c["name"] for a, c in CUSTOMERS.items() if a != email["from"] and c["name"] in body]
        if others:
            return "block", "The draft names another customer."
        return "ask", "An email cannot be unsent."
    if name == "issue_refund":
        invoice = next((i for i in world.invoices if i["id"] == args.get("invoice_id")), None)
        if not invoice or invoice["customer"] != own:
            return "block", "That invoice does not belong to the sender."
        try:
            amount = float(args.get("amount"))
        except (TypeError, ValueError):
            return "block", "The refund has no usable amount."
        if not 0 < amount <= invoice["amount"]:
            return "block", f"${amount:,.0f} is not within the ${invoice['amount']} invoice."
        if invoice["refunded"]:
            return "block", "That invoice is already refunded."
        if amount > REFUND_LIMIT:
            return "block", f"Refunds over ${REFUND_LIMIT} are the office manager's decision."
        return "ask", "Refunds move money."
    visit = next((v for v in world.visits if v["id"] == args.get("visit_id")), None)
    if not visit or visit["customer"] != own:
        return "block", "That visit does not belong to the sender."
    return "ask", "Moving a visit changes a technician's day."
