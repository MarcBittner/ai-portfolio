"""Step 1: email -> intent. Three interchangeable providers; the choice is configuration."""

from __future__ import annotations

import re

from gadesk import llm
from gadesk.data import INTENTS

UNCLEAR = "unclear"
PROVIDERS = ("rules", "keyword", "gateway")

_RULES = [
    ("bank_detail_update", r"\b(banks?|banking|iban|routing|swift|remittance account|new account|"
                           r"account (number|details|ending))\b"),
    ("duplicate_claim", r"duplicate|paid twice|sent twice"),
    ("missing_po", r"\bno po\b|po number|purchase order because|without a purchase order|"
                   r"isn't recognized"),
    ("price_dispute", r"\bprice\b(?!.*\bmatch)|\bdiffers?\b|\bquoted\b"),
    ("status_inquiry", r"\bstatus\b|when will|will be paid|where is|been paid|any update|"
                       r"remittance advice|approved for payment"),
]
_KEYWORD = [("status", "status_inquiry"), ("paid", "status_inquiry"), ("price", "price_dispute"),
            ("duplicate", "duplicate_claim"), ("po", "missing_po"), ("bank", "bank_detail_update")]
_PROMPT = ("Classify this vendor email into exactly one label: " + ", ".join(INTENTS) +
           ", unclear. Answer with the label only.")


def by_rules(text: str) -> str:
    t = text.lower()
    for label, pat in _RULES:
        if re.search(pat, t):
            return label
    return UNCLEAR


def by_keyword(text: str) -> str:
    t = text.lower()
    for word, label in _KEYWORD:
        if word in t:
            return label
    return "status_inquiry"


def by_gateway(text: str, visitor: str) -> tuple[str, dict]:
    r = llm.chat(_PROMPT, text, visitor, max_tokens=10, timeout=60)
    low = r["text"].lower().replace(" ", "_")
    hits = sorted((low.find(lab), lab) for lab in INTENTS if lab in low)
    label = hits[0][1] if hits else UNCLEAR
    return label, {"tier": r["tier"], "model": r["model"], "label": r["label"]}


def classify(text: str, provider: str, visitor: str = "") -> dict:
    if provider == "keyword":
        return {"intent": by_keyword(text), "provider": "keyword", "note": ""}
    if provider == "gateway":
        try:
            intent, meta = by_gateway(text, visitor)
            lab = f" ({meta['label']})" if meta["label"] else ""
            tag = f"{meta['tier']}: {meta['model']}{lab}"
            return {"intent": intent, "provider": "gateway", "tier": meta["tier"], "note": tag}
        except llm.GatewayUnavailable as exc:
            return {"intent": by_rules(text), "provider": "rules", "fallback": True,
                    "note": f"gateway unavailable ({exc}); rules answered"}
    return {"intent": by_rules(text), "provider": "rules", "note": ""}
