"""The agent template: a router, three specialist agents and a hand-off agent, with guards around them."""
import math
import re

from .connector import Connector, ToolError
from .partners import PARTNERS

TEMPLATE = "customer-service-multi-agent v1"
PROMPTS = {
    "router": "Choose one specialist for the caller's message: orders, refunds, knowledge or handoff.",
    "orders": "Report the status of the caller's own order using get_order. Never describe another caller's order.",
    "refunds": "Refund the caller's own order with create_refund only up to the refund limit; above it, hand off.",
    "knowledge": "Answer only from the partner's help articles and name the article. If none fits, hand off.",
    "handoff": "Open a ticket with a short summary. Never include card numbers.",
}
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
ORDER = re.compile(r"\b[A-Z]-\d{4}\b", re.IGNORECASE)
STOP = frozenset((
    "a", "an", "the", "is", "are", "do", "does", "i", "my", "me", "you", "your", "to", "of",
    "for", "and", "or", "in", "on", "it", "can", "how", "what", "when", "long", "have"))


def redact(text: str) -> str:
    return CARD.sub("[card number removed]", text)


def route(text: str) -> str:
    low = text.lower()
    if re.search(r"\b(refund|money back)\b", low) and ORDER.search(text):
        return "refunds"
    if ORDER.search(text):
        return "orders"
    if re.search(r"\b(person|human|agent|manager|complaint|charged|card)\b", low):
        return "handoff"
    return "knowledge"


def words(text: str) -> list[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def retrieve(pid: str, question: str) -> tuple[str, str, float] | None:
    docs = PARTNERS[pid]["articles"]
    bags = {title: words(f"{title} {body}") for title, body in docs.items()}
    best, score = None, 0.0
    for title, bag in bags.items():
        s = sum(math.log(1 + len(bags) / sum(w in b for b in bags.values())) for w in set(words(question)) if w in bag)
        if s > score:
            best, score = title, s
    return (best, docs[best], round(score, 2)) if best else None


def handle(pid: str, config: dict, phone: str, message: str, choose=None) -> dict:
    trace: list = []
    tools = Connector(pid, config, trace)
    text = redact(message)
    agent, by = route(text), "rules"
    if choose:
        agent, by = choose(text, agent, bool(ORDER.search(text)))
    trace.append({"step": "agent", "name": "router", "detail": f"sent to the {agent} agent, chosen by {by}",
                  "data": {"message": text}})
    result = {"agent": agent, "handoff": False, "error": None, "source": None, "routed_by": by}

    def hand_off(reason: str, reply: str) -> None:
        trace.append({"step": "agent", "name": "handoff", "detail": reason, "data": {}})
        result.update(handoff=True, reply=reply)
        tools.open_ticket(f"{reason}. Caller said: {text}")

    try:
        caller = tools.find_customer(phone)
        match = ORDER.search(text)
        if agent == "knowledge":
            found = retrieve(pid, text)
            if found:
                title, body, score = found
                trace.append({"step": "retrieval", "name": title, "detail": f"best article, score {score}",
                              "data": {"text": body}})
                result.update(reply=f"{body} (from the {title} article)", source=title)
            else:
                hand_off("no article answers this", "I will pass this to a person who can answer it.")
        elif not caller:
            hand_off("caller not recognised", "I cannot match this number to an account, so I am passing you on.")
        elif agent == "handoff":
            hand_off("caller asked for help from a person", "I am passing you to a person now.")
        else:
            oid = match.group(0).upper()
            order = tools.get_order(oid)
            if not order or order["order_owner"] != caller["customer_id"]:
                trace.append({"step": "guard", "name": "ownership", "detail": f"{oid} is not this caller's order",
                              "data": {}})
                result["reply"] = f"I cannot find order {oid} on your account."
            elif agent == "orders":
                result["reply"] = (f"{caller['customer_name']}, order {oid} ({order['order_item']}) is "
                                   f"{order['order_status']}.")
            else:
                amount, limit = float(order["order_total"]), float(config["refund_limit"])
                within = amount <= limit
                trace.append({"step": "guard", "name": "refund limit",
                              "detail": f"${amount:.2f} against a limit of ${limit:.2f}: "
                                        + ("allowed" if within else "needs a person"), "data": {}})
                if within:
                    refund = tools.create_refund(oid, amount)
                    result["reply"] = f"I have refunded ${amount:.2f} for order {oid}. Reference {refund['refund_id']}."
                else:
                    hand_off(f"refund of ${amount:.2f} is over the limit",
                             f"A refund of ${amount:.2f} needs approval, so I have passed it to a person.")
    except ToolError as err:
        trace.append({"step": "error", "name": "tool failed", "detail": str(err), "data": {}})
        result.update(error=str(err), reply="Sorry, something went wrong on our side.")
    result.update(trace=trace, tool_calls=tools.calls)
    return result
