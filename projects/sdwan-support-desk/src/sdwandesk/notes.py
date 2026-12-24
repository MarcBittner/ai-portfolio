"""The customer update and the carrier escalation. Code writes the facts; a model may reword the
customer update, and its text is kept only if it adds no number and makes no promise."""

from __future__ import annotations

import re
from typing import Any

from . import llm
from .tickets import BY_ID, test_fix

PROMISE = re.compile(
    r"\b(guarantee[ds]?|never|won't happen|will not happen|by (noon|tonight|tomorrow|end of day)|"
    r"within \w+ (minutes?|hours?|days?)|refund|credit)\b",
    re.I,
)


def customer_template(tid: str, fid: str) -> str:
    t = BY_ID[tid]
    change = next(f["label"] for f in t["fixes"] if f["id"] == fid)
    return (
        f'Hello, about {t["id"]} at your {t["site"]}: you told us "{t["title"].lower()}". '
        f"What we found: {t['cause']} What we are doing: {change[0].lower() + change[1:]}. "
        "We tested the change on a copy of your configuration first. Please reply if you still see the problem."
    )


def carrier_note(tid: str) -> str | None:
    t = BY_ID[tid]
    name = t["carrier"]
    if not name:
        return None
    s = t["state"]()
    x = s["wan"][name]
    seen = (
        "Circuit is down."
        if not x["up"]
        else (
            f"Measured latency {x['latency']} ms, jitter {x['jitter']} ms, packet loss {x['loss']}%."
        )
    )
    if tid == "T-1042":
        seen = f"Circuit is up. BGP to {s['bgp']['neighbor']} is in Active. Please confirm your AS and neighbor settings."
    return (
        f"To: {x['carrier']} NOC\nSubject: {t['priority']} circuit {x['circuit']}, {t['site']}\n\n"
        f"{seen}\nPlease open a ticket, test the circuit and send us your reference number.\n"
        f"Our reference: {t['id']}."
    )


def validate(facts: str, text: str) -> str | None:
    """None if the text is acceptable, else why it was rejected."""
    if not text.strip() or len(text) > 700:
        return "empty or too long"
    allowed = set(re.findall(r"\d+", facts))
    stray = [n for n in re.findall(r"\d+", text) if n not in allowed]
    if stray:
        return f"adds the number {stray[0]}, which is not in the facts"
    m = PROMISE.search(text)
    if m and m.group(0).lower() not in facts.lower():
        return f'makes a promise ("{m.group(0)}")'
    return None


def draft(tid: str, fid: str, use_llm: bool, visitor: str = "") -> dict[str, Any]:
    if not test_fix(tid, fid)["passes"]:
        raise ValueError("that fix does not pass its checks")
    base = customer_template(tid, fid)
    out = {
        "customer": base,
        "carrier": carrier_note(tid),
        "source": "fixed wording from the ticket facts",
        "rejected": None,
    }
    if not use_llm:
        return out
    if not llm.enabled():
        return {**out, "source": llm.source_label(None)}
    try:
        reply = llm.chat(
            "You are a network support engineer. Rewrite the update for a customer who is not technical: "
            "3 to 5 short sentences, friendly and plain. Use only the facts given. Add no numbers, dates or promises.",
            base,
            visitor,
            220,
        )
    except llm.LimitReached:
        return {**out, "source": "model limit reached for today, fixed wording kept"}
    if reply is None:
        return {**out, "source": llm.source_label(None)}
    why = validate(base, reply.text)
    if why:
        return {**out, "source": llm.source_label(reply, used_fallback=True), "rejected": why}
    return {**out, "customer": reply.text.strip(), "source": llm.source_label(reply)}
