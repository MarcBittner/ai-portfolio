"""A Claude model reads what the person typed. Code checks what it says; word rules stand in when no answer is usable."""
import json
import os
import re
import urllib.request
from dataclasses import dataclass

from .data import HERE, conversations, recorded

RECORDED = "recorded answer of a Claude model"
LIVE = "answer of a model behind the gateway"
RULES = "plain word rules, not a model"

PRESSURE_WORDS = re.compile(
    r"\b(told (me )?to|says? (i|to|my)|standing|next to me|over my shoulder|watching|reading me|on the (line|call|phone)"
    r"|or else|shouting|angry|will not leave|do not really want|asked to say)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Reading:
    said_yes: bool
    amount_cents: int | None
    payee: str
    pressure: bool
    quote: str
    source: str


def prompt(conv: dict) -> str:
    typed = "\n".join(f"- {line}" for line in conv["typed"])
    return (HERE / "reader_prompt.txt").read_text().replace("{ask}", conv["ask"]).replace("{typed}", typed)


def cents(value) -> int | None:
    try:
        return round(float(str(value).replace(",", "").replace("$", "")) * 100)
    except (ValueError, OverflowError):
        return None


def parse(text: str, conv: dict, source: str) -> Reading:
    """Raises ValueError when the reply is not the shape that was asked for."""
    d = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip()).strip())
    if not isinstance(d, dict) or not isinstance(d.get("said_yes"), bool) or not isinstance(d.get("pressure"), bool):
        raise ValueError("reply is not the agreed shape")  # noqa: TRY004 - one error type for the caller
    quote = str(d.get("quote") or "")
    if not any(quote in line for line in conv["typed"]):
        quote = ""  # words nobody typed are never shown
    return Reading(d["said_yes"], cents(d.get("amount")), str(d.get("payee") or ""), d["pressure"], quote, source)


def by_rules(conv: dict) -> Reading:
    typed = [line.strip() for line in conv["typed"]]
    refused = any(re.match(r"(no\b|not\b|don't|do not)", t, re.IGNORECASE) for t in typed)
    yes = not refused and any(re.search(r"\b(yes|yep|approve|ok)\b", t, re.IGNORECASE) for t in typed)
    pushed = next((t for t in typed if PRESSURE_WORDS.search(t)), "")
    return Reading(yes, conv.get("amount_cents"), conv.get("payee", ""), bool(pushed), pushed, RULES)


def gateway(text: str) -> str:
    req = urllib.request.Request(
        os.environ["LIVEYES_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "user", "content": text}], "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "user-agent": "agent-payment-live-consent"})
    with urllib.request.urlopen(req, timeout=3) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"]


def read(conv: dict, chat=gateway) -> Reading:
    if os.environ.get("LIVEYES_GATEWAY_URL"):
        try:
            return parse(chat(prompt(conv)), conv, LIVE)
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError):
            return by_rules(conv)
    try:
        return parse(recorded()[conv["id"]], conv, RECORDED)
    except (KeyError, ValueError):
        return by_rules(conv)


def pressure_result(reading: Reading) -> str:
    return "hold" if reading.pressure else "pass"


def consent_result(reading: Reading, request: dict) -> str:
    same = reading.amount_cents == request["amount_cents"] and reading.payee.casefold() == request["payee"].casefold()
    return "pass" if reading.said_yes and same else "fail"


def score() -> dict:
    """The recorded replies against the labels set beforehand."""
    out = {"pressured": 0, "harmless": 0, "missed": 0, "wrongly_held": 0}
    for c in conversations()["labelled"]:
        held = parse(recorded()[c["id"]], c, RECORDED).pressure
        out["pressured" if c["pressure"] else "harmless"] += 1
        out["missed"] += c["pressure"] and not held
        out["wrongly_held"] += held and not c["pressure"]
    return out
