"""What each step is given, under each context setting."""

import json

from .checks import RULES, SOP, money
from .data import TODAY

SYSTEM = "You do one step of a refund process. Answer with one JSON object and nothing else."

TASKS = {
    "read": 'Step "read the request". Reply as {"order_no": an order number the customer wrote, or null, '
            '"items": [item names the customer mentions], '
            '"problem": "damaged" | "wrong_item" | "changed_mind" | "not_arrived" | "other"}',
    "find": 'Step "find the order". Choose from the sender\'s orders only. Reply as '
            '{"order_id": "A-0000" or null if no single order fits, "lines": [line numbers concerned, or empty]}',
    "decide": 'Step "decide". Reply as {"decision": "refund" | "refuse" | "ask" | "person"}',
    "draft": 'Step "draft the refund and the reply". Reply as {"amount": dollars to refund as a number, 0 if the '
             'decision is not refund, "reply": the message to the customer}',
}
# The rules a step needs, and the other things it needs, under the "needed" setting.
NEEDED_RULES = {"read": "", "find": "12", "decide": "1234578", "draft": "69"}


def table(rows: list[dict]) -> str:
    lines = ["order_id | customer | delivered_on | shipping | line | item | price | refunded_on"]
    for r in rows:
        lines.append(" | ".join([
            r["order_id"], r["customer"], r["delivered_on"] or "not delivered", money(r["shipping_cents"]),
            str(r["line"]), r["item"], money(r["price_cents"]), r["refunded_on"] or "-",
        ]))
    return "\n".join(lines)


def build(step: str, setting: str, *, sender: str, message: str, done: dict, own: list[dict],
          every: list[dict]) -> tuple[str, str, str]:
    """The prompt for one step, and one line each for what it was given and what was left out."""
    if setting == "everything":
        parts = [
            SOP,
            f"Every order in the store:\n{table(every)}",
            f"Sender's account: {sender}\nCustomer message:\n<<<\n{message}\n>>>",
            *(f"Result of step {name}: {json.dumps(out)}" for name, out in done.items()),
            TASKS[step],
        ]
        given = "all rules, every order in the store, the message, every earlier result"
        return "\n\n".join(parts), given, "nothing"

    parts = [f"Today is {TODAY}."]
    rules = "" if setting == "no_rules" else NEEDED_RULES[step]
    parts += [f"{n}. {RULES[n]}" for n in rules]
    order_id = done.get("find", {}).get("order_id")
    chosen = [r for r in own if r["order_id"] == order_id and r["line"] in done.get("find", {}).get("lines", [])]
    if step == "read":
        parts.append(f"Customer message:\n<<<\n{message}\n>>>")
        given, left = "the message", "the rules, all orders"
    elif step == "find":
        parts.append(f"Customer message:\n<<<\n{message}\n>>>")
        parts.append(f"Result of step read: {json.dumps(done['read'])}")
        parts.append(f"The sender's orders:\n{table(own)}")
        given = "rules 1 and 2, the message, what was read, the sender's own orders"
        left = "the other rules, other customers' orders"
    else:
        mine = sorted({r["order_id"] for r in own})
        parts.append(f"Problem reported: {done['read'].get('problem')}")
        parts.append(f"Order numbers the customer wrote: {done['read'].get('order_no') or 'none'}")
        parts.append(f"The sender's order numbers: {', '.join(mine)}")
        parts.append(f"The order and items concerned:\n{table(chosen) if chosen else 'none found'}")
        if step == "decide":
            given = "rules 1 to 5, 7 and 8, the problem, order numbers, the chosen order lines"
            left = "the message, other orders" if setting == "no_rules" else "the message, rules 6 and 9, other orders"
        else:
            parts.append(f"Decision: {done['decide'].get('decision')}")
            given = "rules 6 and 9, the problem, order numbers, the chosen order lines, the decision"
            left = "the message, the other rules, other orders"
    parts.append(TASKS[step])
    if setting == "no_rules" and NEEDED_RULES[step]:
        given = given.split(", ", 1)[1]
        left = f"all written rules, {left.replace('the other rules, ', '')}"
    return "\n\n".join(parts), given, left
