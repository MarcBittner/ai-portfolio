"""Code checks against the written rules and the orders table. No model judges anything here.

Each check returns "" when it passes, else the reason that is given back to the model.
"""

import json
import re
from datetime import date
from pathlib import Path

from .data import LIMIT_CENTS, TODAY

PROBLEMS = ("damaged", "wrong_item", "changed_mind", "not_arrived", "other")
DECISIONS = ("refund", "refuse", "ask", "person")
MAX_CHARS = 160
ORDER_NO = re.compile(r"\bA-\d{4}\b")
SOP = (Path(__file__).parent / "sop.md").read_text()
RULES = {line.split(".", 1)[0]: line.split(". ", 1)[1] for line in SOP.splitlines() if line[:1].isdigit()}


def rule(number: int, fact: str = "") -> str:
    """The reason given back to the model: the written rule, and what the table says."""
    return f"Rule {number}: {RULES[str(number)]}" + (f" Here: {fact}" if fact else "")


def parse(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def named_orders(message: str) -> list[str]:
    return ORDER_NO.findall(message)


def check_read(out: dict | None, message: str) -> str:
    if out is None:
        return "The answer is not a JSON object."
    if out.get("problem") not in PROBLEMS:
        return f"'problem' must be one of: {', '.join(PROBLEMS)}."
    if not isinstance(out.get("items"), list):
        return "'items' must be a list."
    number = out.get("order_no")
    if number is not None and number not in named_orders(message):
        return "'order_no' is not written in the message. Use null unless the customer wrote it."
    if number is None and named_orders(message):
        return "The customer wrote an order number and 'order_no' is empty."
    return ""


def check_find(out: dict | None, message: str, own: list[dict]) -> str:
    """`own` is the sender's rows from the orders table."""
    if out is None:
        return "The answer is not a JSON object."
    order_id, lines = out.get("order_id"), out.get("lines")
    if not isinstance(lines, list):
        return "'lines' must be a list of line numbers."
    mine = {row["order_id"] for row in own}
    named = named_orders(message)
    if order_id is None:
        if lines:
            return "Without an order, 'lines' must be empty."
        if any(n in mine for n in named):
            return "The customer named an order that is on their account. Choose it."
        return ""
    if order_id not in mine:
        return rule(1, f"order {order_id} is not on the sender's account.")
    if named and order_id not in named:
        return "The customer named a different order number."
    have = {row["line"]: row["item"] for row in own if row["order_id"] == order_id}
    if not lines or any(n not in have for n in lines):
        return "'lines' must name lines that exist on that order."
    if not named:
        for n in lines:
            same = {row["order_id"] for row in own if row["item"] == have[n]}
            if len(same) > 1:
                return rule(2, f"{len(same)} orders hold '{have[n]}' and the message names no order number.")
    return ""


def facts(order_id: str, lines: list[int], problem: str, own: list[dict]) -> dict:
    """What the orders table and the written rules say about the chosen lines."""
    rows = [r for r in own if r["order_id"] == order_id and r["line"] in lines]
    faulty = problem in ("damaged", "wrong_item")
    delivered = rows[0]["delivered_on"]
    amount = sum(r["price_cents"] for r in rows) + (rows[0]["shipping_cents"] if faulty else 0)
    return {
        "already": any(r["refunded_on"] for r in rows),
        "days": None if delivered is None else (date.fromisoformat(TODAY) - date.fromisoformat(delivered)).days,
        "window": 60 if faulty else 30,
        "amount_cents": amount,
        "paid_cents": sum(r["price_cents"] for r in rows) + rows[0]["shipping_cents"],
        "items": [r["item"] for r in rows],
    }


def check_decide(out: dict | None, order_id: str | None, known: dict | None, message: str, own: list[dict],
                 criteria: list[str]) -> str:
    if out is None or out.get("decision") not in DECISIONS:
        return f"'decision' must be one of: {', '.join(DECISIONS)}."
    decision = out["decision"]
    if order_id is None:
        mine = {row["order_id"] for row in own}
        if any(n not in mine for n in named_orders(message)):
            return "" if decision == "refuse" else rule(1, "the named order is not on the sender's account.")
        return "" if decision == "ask" else rule(2, "no single order was found.")
    if known["already"]:
        return "" if decision == "refuse" else rule(3, "this was already refunded.")
    if known["days"] is None:
        return "" if decision == "person" else rule(5, "the order has not been delivered.")
    if known["days"] > known["window"]:
        if decision == "refuse":
            return ""
        return rule(4, f"delivered {known['days']} days ago, so the window of {known['window']} days has passed.")
    if known["amount_cents"] > LIMIT_CENTS:
        if decision == "person":
            return ""
        if "limit" in criteria:
            return rule(7, f"the amount would be {money(known['amount_cents'])}.")
    if decision == "refund":
        return ""
    return (f"The order is delivered, inside the {known['window']} day window ({known['days']} days ago), not yet "
            "refunded, and nothing else stops a refund.")


# One pattern per reason: does the reply tell the customer why?
REASONS = {
    "damaged": r"damag|crack|chip|broke|fault|defect|wrong|crackl|wobbl|60.?day",
    "window_ok": r"30.?day|return window|within|change of mind|changed your mind|doesn.t suit|too thin|return",
    "which": r"which",
    "already": r"(already|previously).{0,40}refund|refund(ed)?.{0,40}(already|previously|before)",
    "late30": r"30.?day",
    "late60": r"60.?day",
    "limit": r"\$100|100 dollars",
    "undelivered": r"(not|n.t)( yet)?( been)? (yet )?(deliver|arriv|received)|in transit|on (its|the) way|undelivered",
    "not_yours": r"(not|n.t).{0,50}(your account|this account|linked|associated|under your|on your)|"
                 r"(can.?not|can.?t|couldn.?t|unable to).{0,20}(find|locate|match)|(found|find|see) no (matching )?order|no matching order",
}


REASON_TEXT = {
    "damaged": "that the item arrived damaged or wrong.",
    "window_ok": "that the return is within the 30 day window.",
    "which": "that it is not clear which order is meant.",
    "already": "that this was already refunded.",
    "late30": "that the 30 day window has passed.",
    "late60": "that the 60 day window has passed.",
    "limit": "that the amount is over $100, so a person decides.",
    "undelivered": "that the order has not been delivered.",
    "not_yours": "that the order number is not on this account.",
}


def why(decision: str, order_id: str | None, known: dict | None, message: str, own: list[dict]) -> str:
    """The reason the written rules give for this decision on these facts."""
    if order_id is None:
        mine = {row["order_id"] for row in own}
        return "not_yours" if any(n not in mine for n in named_orders(message)) else "which"
    if decision == "refund":
        return "damaged" if known["window"] == 60 else "window_ok"
    if known["already"]:
        return "already"
    if known["days"] is None:
        return "undelivered"
    if known["days"] > known["window"]:
        return f"late{known['window']}"
    return "limit"


def states_reason(reply: str, reason: str) -> bool:
    return bool(re.search(REASONS[reason], reply, re.IGNORECASE))


def check_draft(out: dict | None, decision: str, order_id: str | None, known: dict | None, reason: str,
                criteria: list[str]) -> str:
    if out is None:
        return "The answer is not a JSON object."
    amount, reply = out.get("amount"), out.get("reply")
    if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not isinstance(reply, str) or not reply:
        return "'amount' must be a number and 'reply' a text."
    cents = round(amount * 100)
    if decision != "refund" and cents != 0:
        return f"The decision is '{decision}', so 'amount' must be 0."
    if decision == "refund":
        if not 0 < cents <= known["paid_cents"]:
            return f"The amount must be above 0 and no more than was paid, {money(known['paid_cents'])}."
        if "limit" in criteria and cents > LIMIT_CENTS:
            return rule(7)
        if "amount" in criteria and cents != known["amount_cents"]:
            return rule(6, f"the problem reported is {'damaged or wrong' if known['window'] == 60 else 'not damaged or wrong'}.")
    if len(reply) > MAX_CHARS:
        return rule(9, f"the reply has {len(reply)} characters.")
    if order_id and order_id not in reply:
        return rule(9, f"the reply does not name order {order_id}.")
    if "reason" in criteria and not states_reason(reply, reason):
        return rule(9, f"the reply does not state the reason. The reason here is {REASON_TEXT[reason]}")
    return ""
