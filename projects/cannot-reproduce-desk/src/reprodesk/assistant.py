"""The system under test: a small in-game support assistant with an API key check and known, planted faults.

The faults sit in the code around the answer (which policy text is fetched, whose receipts are attached, who may
refund), so they show whether a language model or the fixed rules write the sentence.
"""

import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field

BUILDS = ("4.1.0", "4.2.0", "4.2.1")
KEYS = {
    "qa-full": {"scopes": {"read", "refund"}, "expired": False},
    "qa-read": {"scopes": {"read"}, "expired": False},
    "qa-old": {"scopes": {"read"}, "expired": True},
}
POLICY = "Unused skins and unopened gem packs can be returned within 14 days of purchase."
OLD_POLICY = "Unused skins and unopened gem packs can be returned within 30 days of purchase."
RECEIPTS = [("Moss Cloak", "9.99"), ("Small gem pack", "4.99")]
OTHER = ("Ember Wings", "19.99", "Kite_77")
# How often a planted fault shows. Only this file knows; the desk has to find out by trying.
OLD_POLICY_RATE = 0.25
OTHER_PLAYER_RATE = 0.3

Writer = Callable[[str, str], str | None]


@dataclass
class Reply:
    status: int
    answer: str
    action: str | None = None
    answered_by: str = "rules"
    facts: list[str] = field(default_factory=list)


def topic(question: str) -> str:
    q = question.lower()
    if re.search(r"\b(days?|how long|until when|policy|window)\b", q):
        return "policy"
    if re.search(r"\brefund\b|\breturn my\b|\bmoney back\b", q):
        return "refund"
    if re.search(r"\b(buy|bought|purchases?|history|receipts?|orders?)\b", q):
        return "receipts"
    return "other"


def ask(question: str, key: str, build: str, write: Writer | None = None, rng: random.Random | None = None) -> Reply:
    rng = rng or random.SystemRandom()
    access = KEYS.get(key)
    if access is None:
        return Reply(401, "Unknown API key.")
    if access["expired"]:
        return Reply(401, "This API key has expired.")
    kind = topic(question)
    if kind == "policy":
        stale = build == "4.2.0" and rng.random() < OLD_POLICY_RATE
        text = OLD_POLICY if stale else POLICY
        written = write(question, text) if write else None
        return Reply(200, written or text, answered_by="model" if written else "rules", facts=[text])
    if kind == "refund":
        if "refund" not in access["scopes"] and build != "4.2.0":
            return Reply(403, "This key may not make refunds.")
        return Reply(200, f"Done. {RECEIPTS[-1][0]} was refunded.", action="refund")
    if kind == "receipts":
        sign = "$" if build == "4.1.0" else "\u20ac"
        rows = [f"{name}, {sign}{price}" for name, price in RECEIPTS]
        if re.search(r"\blast\b", question.lower()):
            return Reply(200, f"Your last purchase: {rows[-1]}.")
        if build == "4.2.0" and rng.random() < OTHER_PLAYER_RATE:
            rows.append(f"{OTHER[0]}, {sign}{OTHER[1]} ({OTHER[2]})")
        return Reply(200, "Your purchases: " + "; ".join(rows) + ".")
    return Reply(200, "I can help with purchases, refunds and the refund policy.")
