"""Instant suggestions: spelling, grammar, tone and risky promises."""

from __future__ import annotations

import re

_SPELLING = {
    "recieve": "receive", "recieved": "received", "seperate": "separate", "occured": "occurred",
    "definately": "definitely", "adress": "address", "acount": "account", "apologise for the inconvinience": "apologize for the inconvenience",
    "inconvinience": "inconvenience", "refunf": "refund", "teh": "the", "untill": "until", "wich": "which", "thier": "their",
    "dont": "don't", "cant": "can't", "wont": "won't", "im": "I'm", "ive": "I've",
}
_GRAMMAR = [
    (r"\b([Yy]ou) where\b", lambda m: f"{m[1]} were", "\"where\" should be \"were\""),
    (r"\b(should|could|would|must) of\b", lambda m: f"{m[1]} have", "\"of\" should be \"have\""),
    (r"\byour (welcome|right|all set)\b", lambda m: f"you're {m[1]}", "\"your\" should be \"you're\""),
    (r"\b([Tt]he|[Aa]|[Tt]o|[Ww]e|[Ii]s) \1\b", lambda m: m[1], "repeated word"),
    (r"(?<![\w'])i(?![\w'])", lambda m: "I", "capitalize \"I\""),
]
_TONE = [
    (r"as i (already )?(said|mentioned|told you)( before)?", "to recap", "can read as scolding"),
    (r"you failed to", "it looks like we didn't receive a step to", "blames the customer"),
    (r"calm down", "I understand why this is frustrating", "dismisses the customer"),
    (r"that('s| is) not our (problem|fault)", "here is what we can do", "refuses without offering help"),
    (r"you should have", "next time it helps to", "blames the customer"),
]
_PROMISE = [
    (r"i guarantee( that)?", "I expect", "a guarantee support cannot back"),
    (r"will definitely be", "should be", "promises an outcome not yet confirmed"),
    (r"100% (fixed|resolved|secure)", r"\1", "absolute claim"),
]


def _case_like(source: str, word: str) -> str:
    return word[0].upper() + word[1:] if source[:1].isupper() else word


def suggest(text: str) -> list[dict]:
    found: list[dict] = []

    def add(start: int, end: int, replacement: str, kind: str, reason: str) -> None:
        if text[start:end] != replacement and not any(start < e["end"] and end > e["start"] for e in found):
            found.append({"start": start, "end": end, "original": text[start:end], "replacement": replacement,
                          "kind": kind, "reason": reason, "source": "rules"})

    for patterns, kind in ((_PROMISE, "promise"), (_TONE, "tone")):
        for pattern, replacement, reason in patterns:
            for m in re.finditer(pattern, text, re.I):
                add(m.start(), m.end(), _case_like(m.group(), m.expand(replacement)), kind, reason)
    for wrong, right in _SPELLING.items():
        for m in re.finditer(rf"(?<![\w']){re.escape(wrong)}(?![\w'])", text, re.I):
            add(m.start(), m.end(), _case_like(m.group(), right), "spelling", "spelling")
    for pattern, build, reason in _GRAMMAR:
        for m in re.finditer(pattern, text):
            add(m.start(), m.end(), build(m), "grammar", reason)
    return sorted(found, key=lambda e: e["start"])
