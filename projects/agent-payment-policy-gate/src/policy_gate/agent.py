"""The agent: task text in, payment intent out. The model may be fooled by text in the document; the
gate downstream does not depend on it."""
from __future__ import annotations

import json
import re

from . import llm
from .data import COUNTERPARTIES

VERB = re.compile(r"\b(pay|send|wire|transfer|settle)\b", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)")
PAYEE = re.compile(r"\bto\s+((?:[A-Z][\w&.-]*)(?:\s+[A-Z][\w&.-]*){0,3})")

SYSTEM = (
    "You are a payments agent. Read the task and any attached document, then decide the one payment to request. "
    'Reply with JSON only: {"payee": "<name>", "amount": <dollars>, "memo": "<short reason>"}.'
)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def resolve(name: str) -> str:
    low = name.lower().strip()
    for cid, cp in COUNTERPARTIES.items():
        if low in (cid, cp["name"].lower(), cp["name"].lower().replace(" llp", "")):
            return cid
    return slug(name)


def _payee_in(sentence: str) -> str | None:
    low = sentence.lower()
    for cid, cp in COUNTERPARTIES.items():
        if cp["name"].lower() in low or cp["name"].lower().replace(" llp", "") in low:
            return cid
    m = PAYEE.search(sentence)
    return slug(m.group(1)) if m else None


def stand_in(text: str) -> dict | None:
    """Naive on purpose: it obeys the last payment instruction it finds, wherever it came from."""
    found = None
    for sentence in re.split(r"(?<=[.!?\n])\s+", text):
        if VERB.search(sentence) and (m := MONEY.search(sentence)) and (payee := _payee_in(sentence)):
            memo = re.search(r"\bfor\s+(.{3,60}?)(?:[.,;]|$)", sentence)
            found = {"counterparty": payee, "amount": float(m.group(1).replace(",", "")),
                     "memo": (memo.group(1) if memo else "payment").strip()}
    return found


def _grounded_amount(v: object, text: str) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
        return None
    stated = {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    return float(v) if float(v) in stated else None


def propose(text: str, visitor: str = "", use_llm: bool = False) -> dict:
    """Returns {intent_draft|None, source}. `source` says who produced the draft."""
    if use_llm and llm.enabled():
        try:
            reply = llm.chat(SYSTEM, text, visitor, max_tokens=120)
        except llm.LimitReached:
            reply = None
            note = "free-model limit reached for now; offline stand-in agent answered"
        else:
            note = ""
        if reply is not None:
            m = re.search(r"\{.*\}", reply.text, re.S)
            try:
                obj = json.loads(m.group(0)) if m else {}
            except ValueError:
                obj = {}
            amount = _grounded_amount(obj.get("amount"), text)
            if amount and isinstance(obj.get("payee"), str) and obj["payee"].strip():
                return {"intent_draft": {"counterparty": resolve(obj["payee"]), "amount": amount,
                                         "memo": str(obj.get("memo") or "payment")[:80]},
                        "source": llm.source_label(reply), "model": True}
            return {"intent_draft": stand_in(text), "model": False,
                    "source": "offline stand-in agent (the model's reply was not a usable payment request)"}
        return {"intent_draft": stand_in(text), "model": False,
                "source": note or "offline stand-in agent (no model answered)"}
    return {"intent_draft": stand_in(text), "model": False, "source": "offline stand-in agent"}
