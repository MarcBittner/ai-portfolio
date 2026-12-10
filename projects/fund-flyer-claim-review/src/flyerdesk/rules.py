"""A fictional firm's marketing policy and the checks that apply it, one claim at a time."""

import re

RULES = {
    "GUARANTEE": {"section": "2.1", "title": "No promised results", "waivable": False,
                  "text": "Material must not promise or guarantee an investment result."},
    "SUPERLATIVE": {"section": "2.2", "title": "No unsupported superlatives", "waivable": True,
                    "text": "Words such as best, leading or number one need a named, dated source."},
    "NET": {"section": "3.1", "title": "Net beside gross", "waivable": False,
            "text": "Gross performance must be shown together with net performance."},
    "PERIODS": {"section": "3.2", "title": "Standard time periods", "waivable": True,
                "text": "Fund returns must show 1, 5 and 10 year figures, or since inception."},
    "PASTPERF": {"section": "3.3", "title": "Past-performance disclaimer", "waivable": False,
                 "text": "A return figure needs a statement that past performance does not guarantee future results."},
    "HYPOTHETICAL": {"section": "3.4", "title": "No hypothetical returns to retail", "waivable": False,
                     "text": "Hypothetical or back-tested performance must not appear in retail material."},
    "TESTIMONIAL": {"section": "4.1", "title": "Paid testimonials disclosed", "waivable": True,
                    "text": "A client quote must say whether the client was paid."},
    "SAFETY": {"section": "4.2", "title": "Safety claims name the risk", "waivable": True,
               "text": "Calling an investment safe or low-risk requires saying that money can be lost."},
}

_GUARANTEE = re.compile(
    r"(?<!not )\bguaranteed?\b(?! future)|\brisk[- ]free\b|\bwill (?:deliver|return|outperform|grow)\b", re.I)
_SUPER = re.compile(r"\b(?:best|leading|unmatched|number one|top-performing)\b", re.I)
_BENIGN = re.compile(r"\bbest (?:interests?|efforts)\b|\bleading indicators\b", re.I)
_RETURN = re.compile(r"\b(?:return(?:ed|s)?|gained|yield(?:ed|s)?|irr)\b[^.]*?\d+(?:\.\d+)?%|\d+(?:\.\d+)?% "
                     r"(?:gross |net )?(?:annual )?(?:return|yield|irr)", re.I)
_GROSS = re.compile(r"\bgross\b", re.I)
_NET = re.compile(r"\bnet\b", re.I)
_HYPO = re.compile(r"\bhypothetical(?:ly)?\b|\bback-?tested\b|\bwould have (?:earned|returned|grown)\b", re.I)
_QUOTE = re.compile(r"[\"“][^\"”]+[\"”][^.]*\b(?:says|said)\b", re.I)
_SAFE = re.compile(r"\b(?:safe|low[- ]risk|secure place)\b", re.I)


def claims(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def check_claim(claim: str, document: str) -> list[dict]:
    """Findings for one claim. Disclaimers and time periods are read from the whole document."""
    doc = document.lower()
    out: list[dict] = []

    def flag(rule: str, match: re.Match) -> None:
        out.append({"rule": rule, "words": match.group(0), **RULES[rule]})

    if claim.lower().startswith("past performance"):
        return out
    if m := _GUARANTEE.search(claim):
        flag("GUARANTEE", m)
    if m := _SUPER.search(_BENIGN.sub("", claim)):
        flag("SUPERLATIVE", m)
    if m := _HYPO.search(claim):
        flag("HYPOTHETICAL", m)
    if (m := _QUOTE.search(claim)) and not re.search(r"\b(?:paid|compensat\w+)\b", doc):
        flag("TESTIMONIAL", m)
    if (m := _SAFE.search(claim)) and not re.search(r"\blose (?:money|value)\b|\bloss of principal\b", doc):
        flag("SAFETY", m)
    if m := _RETURN.search(claim):
        if _GROSS.search(claim) and not _NET.search(claim):
            flag("NET", m)
        if not ("since inception" in doc or all(f"{n}-year" in doc for n in (1, 5, 10))):
            flag("PERIODS", m)
        if "past performance" not in doc:
            flag("PASTPERF", m)
    return out


def check_document(text: str) -> list[dict]:
    return [{"n": i, "text": c, "findings": check_claim(c, text)} for i, c in enumerate(claims(text))]
