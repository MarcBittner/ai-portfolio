"""Model providers behind one call signature. 'model-a' and 'model-b' are simulated: a cue-based
classifier whose output is corrupted by seeded faults, so guardrails have something real to catch.
'live' goes through the shared gateway. 'rules' is the last-resort keyword fallback."""

from __future__ import annotations

import hashlib
import json
import re

from . import llm
from .corpus import LABELS

CHAOS = {
    "calm": {"model-a": 0.0, "model-b": 0.0},
    "flaky": {"model-a": 0.35, "model-b": 0.10},
    "outage": {"model-a": 1.0, "model-b": 0.10},
}
FAULTS = ("timeout", "malformed", "bad_label", "ungrounded_quote", "wrong_label")
LATENCY_MS = {"model-a": 900, "model-b": 400, "rules": 2}
PRICE = {"model-a": 1.0, "model-b": 0.3, "live": 0.0, "rules": 0.0}

CUES = {
    "hot": ("shipped them anyway", "delete the failure", "backdated", "out of tolerance"),
    "privileged": ("counsel advises", "legal advice", "work product", "legal opinion", "per outside counsel"),
    "responsive": ("valve", "invoice", "purchase order", "delivery"),
}
SYSTEM = (
    "You label one litigation document excerpt. Reply with JSON only: "
    '{"label": "hot|privileged|responsive|not_responsive", "quote": "<8 words copied from the text>"}. '
    "hot = admission or concealment; privileged = lawyer-client advice; responsive = about the valve contract."
)


class ProviderTimeout(Exception):
    pass


def _h(*parts: object) -> float:
    d = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(d[:6], "big") / 2**48


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?:])\s+|\n+", text) if s.strip()]


def classify(text: str, rich: bool = True) -> tuple[str, str]:
    """(label, verbatim quote) from keyword cues; the same function backs simulated models and rules."""
    low = text.lower()
    body = text.split("\n\n", 1)[-1]
    for label in ("hot", "privileged", "responsive"):
        cues = CUES[label]
        if not rich:
            cues = {"hot": ("delete", "backdated"), "privileged": ("legal", "attorney", "counsel"),
                    "responsive": ("valve",)}[label]
        for cue in cues:
            if cue in low:
                hit = next((s for s in _sentences(body) if cue in s.lower()), "")
                return label, hit
    return "not_responsive", (_sentences(body) or [""])[0]


def _words(quote: str, n: int = 8) -> str:
    return " ".join(quote.split()[:n])


def simulated(provider: str, text: str, chaos: str, attempt: int, seed: int = 7) -> str:
    label, quote = classify(text)
    quote = _words(quote)
    p = CHAOS[chaos][provider]
    if p >= 1.0:
        raise ProviderTimeout(provider)
    if _h(provider, text, attempt, seed, "fault") >= p:
        return json.dumps({"label": label, "quote": quote, "confidence": 0.92})
    fault = FAULTS[int(_h(provider, text, attempt, seed, "kind") * len(FAULTS))]
    if fault == "timeout":
        raise ProviderTimeout(provider)
    if fault == "malformed":
        return '{"label": "' + label + '", "quote": "' + quote[:12]
    if fault == "bad_label":
        return json.dumps({"label": "likely " + label, "quote": quote, "confidence": 0.9})
    if fault == "ungrounded_quote":
        return json.dumps({"label": label, "quote": "the parties discussed the matter at length", "confidence": 0.9})
    wrong = LABELS[(LABELS.index(label) + 1) % len(LABELS)]
    return json.dumps({"label": wrong, "quote": quote, "confidence": 0.93})


def rules(text: str) -> str:
    label, quote = classify(text, rich=False)
    return json.dumps({"label": label, "quote": _words(quote), "confidence": 0.5})


def live(text: str, visitor: str) -> tuple[str, str]:
    reply = llm.chat(SYSTEM, text[:700], visitor=visitor, max_tokens=60)
    if reply is None:
        raise ProviderTimeout("live")
    return reply.text, reply.label or reply.tier
