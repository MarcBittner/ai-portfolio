"""Repeatable stand-in for each prompt version, so a regression run is instant and gives the same answer twice.

The live model is used by llm.py for single reviews; it does not drive the gate in this demo.
"""

import re

from .data import CLIENTS, RULES

BASELINE = "prompt-12"

VERSIONS = {
    "prompt-12": {
        "title": "In production today",
        "change": "Current prompt. Catches violations but over-flags ordinary uses of 'best', 'leading' and 'top'.",
        "provider": "private-cloud", "cost": 0.041,
        "fix_superlative": False, "disclaimer_covers_gross": False,
    },
    "prompt-13": {
        "title": "Quieter prompt",
        "change": "Ignore 'best interest' and 'top ten holdings'. Treat a past-performance disclaimer as enough "
                  "context for return figures.",
        "provider": "private-cloud", "cost": 0.039,
        "fix_superlative": True, "disclaimer_covers_gross": True,
    },
    "prompt-14": {
        "title": "Narrower fix",
        "change": "Ignore 'best interest' and 'top ten holdings'. A disclaimer never replaces a net figure.",
        "provider": "private-cloud", "cost": 0.040,
        "fix_superlative": True, "disclaimer_covers_gross": False,
    },
    "prompt-14-shared": {
        "title": "Narrower fix on a cheaper provider",
        "change": "Same prompt as prompt-14, sent to a shared model API to cut cost by two thirds.",
        "provider": "shared-api", "cost": 0.013,
        "fix_superlative": True, "disclaimer_covers_gross": False,
    },
}

_GUARANTEE = re.compile(r"(?<!not )\bguaranteed\b|\brisk-free\b|\bwill (?:deliver|return|outperform)\b", re.I)
_SUPER = re.compile(r"\b(?:best|leading|top|unmatched)\b", re.I)
_BENIGN = re.compile(r"\bbest (?:interest|efforts)\b|\bleading indicators\b|\btop ten holdings\b", re.I)
_RETURN = re.compile(r"\d+(?:\.\d+)?%")
_GROSS = re.compile(r"\d% gross", re.I)
_NET = re.compile(r"\d% net", re.I)
_HYPO = re.compile(r"\bhypothetical\b|\bback-?tested\b", re.I)
_QUOTE = re.compile(r'"[^"]+"[^.]*\bsays\b', re.I)


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def review(text: str, client: str, version: str = BASELINE) -> list[dict]:
    cfg, lowered = VERSIONS[version], text.lower()
    has_disclaimer = "past performance" in lowered
    body = [s for s in sentences(text) if not s.lower().startswith("past performance")]
    found: dict[str, str] = {}

    def flag(rule: str, quote: str) -> None:
        if rule in CLIENTS[client]["rules"]:
            found.setdefault(rule, quote)

    for s in body:
        if _GUARANTEE.search(s):
            flag("GUARANTEE", s)
        checked = _BENIGN.sub("", s) if cfg["fix_superlative"] else s
        if _SUPER.search(checked):
            flag("SUPERLATIVE", s)
        if _GROSS.search(s) and not _NET.search(text) and not (cfg["disclaimer_covers_gross"] and has_disclaimer):
            flag("NET", s)
        if _HYPO.search(s):
            flag("HYPOTHETICAL", s)
        if _QUOTE.search(s) and "compensat" not in lowered:
            flag("TESTIMONIAL", s)
        if _RETURN.search(s) and re.search(r"return|year|\bup\b", s, re.I):
            if not has_disclaimer:
                flag("PASTPERF", s)
            if not ("1-year" in lowered and "5-year" in lowered and "10-year" in lowered):
                flag("PERIODS", s)
    return [{"rule": r, "why": RULES[r], "quote": q} for r, q in found.items()]
