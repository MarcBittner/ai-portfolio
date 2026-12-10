"""A model reads an unfamiliar processor error; fixed rules decide how far to trust it."""

import json
import re

from regpay import llm

SAFE = "not_charged"
UNKNOWN = "may_have_charged"
DECLINED = "declined"

ACTIONS = {
    SAFE: "Safe to send to the backup processor.",
    UNKNOWN: "Do not switch processors. Retry with the same key or look the charge up.",
    DECLINED: "The bank said no. Ask for another card; do not retry.",
}

# Only these phrases prove the money was not taken.
PROOF_NOT_SENT = (
    r"econnrefused",
    r"connection refused",
    r"could not resolve|enotfound",
    r"not accepted",
    r"before (the )?request was sent",
    r"nothing was sent",
)
PROOF_DECLINED = (r"card declined", r"insufficient funds", r"do not hono", r"expired card")
SIGNS_SENT = r"time(d)? ?out|hang up|reset|after .*sent|processing|pending|502|504"

SYSTEM = (
    "You triage card processor errors at a shop register. Reply with JSON only: "
    '{"outcome": "not_charged" | "may_have_charged" | "declined", '
    '"reason": "<one short sentence>"}. '
    "Use not_charged only if the request certainly never reached the processor or was refused."
)

SAMPLES = [
    "Gateway said: 504 upstream did not answer within 30000 ms",
    "socket hang up after request body was sent",
    "connect ECONNREFUSED 10.2.0.4:443",
    "Terminal link dropped mid-transaction, host status unavailable",
    "Issuer response 51: insufficient funds",
]


def rules(message: str) -> str:
    m = message.lower()
    if any(re.search(p, m) for p in PROOF_DECLINED):
        return DECLINED
    if any(re.search(p, m) for p in PROOF_NOT_SENT) and not re.search(SIGNS_SENT, m):
        return SAFE
    return UNKNOWN


def parse(text: str) -> tuple[str, str] | None:
    found = re.search(r"\{.*\}", text, re.S)
    if not found:
        return None
    try:
        data = json.loads(found.group(0))
        outcome, reason = data["outcome"], str(data.get("reason", ""))
    except (ValueError, KeyError, TypeError):
        return None
    return (outcome, reason[:240]) if outcome in ACTIONS else None


def triage(message: str, visitor: str = "") -> dict:
    ruled = rules(message)
    model, source, reason, why = None, "rules only", "", ""
    try:
        reply = llm.chat(SYSTEM, message, max_tokens=80, visitor=visitor)
        parsed = parse(reply.text)
        if parsed:
            model, reason = parsed
            source = reply.source
        else:
            why = "the model's reply was not usable"
    except llm.Unavailable as e:
        why = f"model unavailable ({e})"

    final, gate = ruled, why
    if model == ruled:
        gate = "model and rules agree"
    elif model == SAFE:
        gate = "overruled: nothing in this message proves the money was not taken"
    elif model == UNKNOWN:
        final, gate = UNKNOWN, "model is more cautious than the rules, so caution wins"
    elif model == DECLINED:
        final, gate = ruled, "overruled: no decline code in the message"
    return {
        "model": model,
        "model_reason": reason,
        "rules": ruled,
        "final": final,
        "action": ACTIONS[final],
        "gate": gate,
        "source": source,
    }
