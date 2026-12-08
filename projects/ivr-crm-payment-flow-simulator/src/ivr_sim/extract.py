"""Requirements text -> feature list. A model proposes, the code validates against a closed vocabulary."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .flow import FEATURES, normalise_features

PATTERNS = {
    "account_lookup": r"account number|look(?:s|ed)? (?:the )?account|look up|identify the caller",
    "balance": r"balance|amount due|owe",
    "payment": r"\bpay\b|\bpays\b|payment|\bcard\b",
    "crm_note": r"\bnote\b|log (?:a|the)|update the crm|record the payment",
    "hours_routing": r"after hours|outside business hours|business hours|working hours|\bclosed\b",
    "callback": r"call ?-?back",
}
NEG = re.compile(r"\b(no|not|never|without|don't|do not|cannot|can't)\b", re.I)
SYSTEM = ("You read contact center requirements and list which IVR features they ask for. Features: "
          + ", ".join(FEATURES) + ". Reply with only a JSON list of feature names, nothing else.")


def keyword_features(text: str) -> list[str]:
    found: set[str] = set()
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        for feat, pat in PATTERNS.items():
            m = re.search(pat, sentence, re.I)
            if m and not NEG.search(sentence[: m.start()]) and not re.search(r"\b(no|not|without) (?:\w+ ){0,3}(?:" + pat + ")", sentence, re.I):
                found.add(feat)
    return normalise_features(found)


def parse_model(text: str) -> list[str] | None:
    m = re.search(r"\[[^\[\]]*\]", text)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(data, list) or not data or not all(isinstance(x, str) and x in FEATURES for x in data):
        return None
    return normalise_features(data)


def extract(text: str, visitor: str = "", use_llm: bool = False) -> dict[str, Any]:
    base = keyword_features(text)
    out: dict[str, Any] = {"baseline": base, "model": None, "features": base, "source": llm.source_label(None)}
    if not use_llm:
        out["source"] = "keyword rules (model not requested)"
        return out
    reply = llm.chat(SYSTEM, text, visitor, max_tokens=60)
    if reply is None:
        return out
    got = parse_model(reply.text)
    out["model_raw"] = reply.text[:200]
    if got is None:
        out["source"] = llm.source_label(reply, used_fallback=True)
        return out
    out["model"], out["features"] = got, got
    out["source"] = llm.source_label(reply)
    return out
