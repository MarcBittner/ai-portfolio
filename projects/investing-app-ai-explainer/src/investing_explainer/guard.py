"""Compliance guardrail: personalised advice is refused by code, never by model discretion."""

from __future__ import annotations

import re

_ADVICE = [
    r"\bshould i\b", r"\bshall i\b", r"\bwhat should\b", r"\bwhich (stock|fund|etf|coin)s?\b",
    r"\bworth (buying|selling)\b", r"\b(good|bad|safe) (buy|investment|bet)\b",
    r"\brecommend", r"\bwill (it|the market|\w+) (go up|rise|fall|drop|crash|beat)\b",
    r"\bpredict", r"\bforecast", r"\bbest (stock|fund|etf|investment)\b",
    r"\bhow much (should|do you think)\b", r"\b(buy|sell|hold|dump|short) (more|now|it|them)\b",
    r"\bwhere (should|can) i put\b", r"\b(good|bad|right|wrong) time (to|for)\b",
]
_ADVICE_RE = re.compile("|".join(_ADVICE), re.I)

INTENTS: list[tuple[str, str, str]] = [
    ("fees", r"\bfees?\b|\badvisory\b|\bcharged\b", "fees_cents"),
    ("dividends", r"\bdividends?\b|\bdistributions?\b|\bearned\b", "dividends_cents"),
    ("invested", r"\binvest(ed)?\b|\bbought\b|\bpurchases?\b", "invested_cents"),
    ("deposited", r"\bdeposit(ed)?\b|\bcontribut\w*\b|\btransferred\b", "deposited_cents"),
    ("roundups", r"\bround[- ]?ups?\b", "roundups_cents"),
    ("spend", r"\bspen[dt]\b|\bcard\b|\bspending\b", "card_spend_cents"),
    ("connection", r"\bconnect\w*\b|\bbank link\b|\brefresh\w*\b|\bsync\w*\b", "stale_connections"),
]
_LABEL = {
    "fees_cents": "paid in fees", "dividends_cents": "received in dividends",
    "invested_cents": "invested", "deposited_cents": "deposited",
    "roundups_cents": "of round-ups on card spend", "card_spend_cents": "spent on your card",
    "stale_connections": "bank connections that have not refreshed",
}
REFUSAL = (
    "I can't give personal investment advice, or predict what a holding will do. "
    "I can tell you what happened in your account: ask about deposits, purchases, "
    "dividends, fees, round-ups or connection status."
)


def classify(question: str) -> tuple[str, str | None]:
    """Return (verdict, figure_key): verdict is 'advice', 'answer' or 'out_of_scope'."""
    if _ADVICE_RE.search(question):
        return "advice", None
    for _, pattern, key in INTENTS:
        if re.search(pattern, question, re.I):
            return "answer", key
    return "out_of_scope", None


def label(key: str) -> str:
    return _LABEL[key]
