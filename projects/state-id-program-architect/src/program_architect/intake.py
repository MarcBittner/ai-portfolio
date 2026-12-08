"""Turns a sentence of policy text into a requirement id. Keyword rules first; a model may pick from
the closed list only when no rule matches, and its answer is discarded if it is not on the list."""

from __future__ import annotations

import re
from typing import Any

from . import data, llm

RULES: list[tuple[str, re.Pattern[str]]] = [
    ("privacy", re.compile(r"\b(track|tracking|record of where|log(?:ged|ging)?|surveil|phone home|which (?:businesses|verifiers|venues))", re.I)),
    ("offline", re.compile(r"\b(offline|no (?:network|signal|connectivity)|without (?:a )?(?:network|signal|internet)|rural)", re.I)),
    ("online", re.compile(r"\b(online portal|web portal|from home|remotely present|website)", re.I)),
    ("access", re.compile(r"\b(accessib|screen[- ]reader|disabilit|wcag|section 508|large[- ]print)", re.I)),
    ("ial2", re.compile(r"\b(ial2|800-63|evidence[- ]check|identity proofing|proof(?:ed)? identity|verify(?:ing)? identity)", re.I)),
    ("govcloud", re.compile(r"\b(data residen|gov(?:ernment)? cloud|fedramp|stay(?:s)? in (?:the )?state|in-state data)", re.I)),
    ("hsm", re.compile(r"\b(hardware (?:security|key|protected)|hsm|fips 140|signing keys?)", re.I)),
    ("revoke", re.compile(r"\b(revok|suspend|invalidat|stolen)", re.I)),
    ("keep_legacy", re.compile(r"\b(mainframe|legacy system|existing (?:records )?system|cannot be replaced|cobol)", re.I)),
    ("interop_mdl", re.compile(r"\b(18013|mobile driv|mdl|airport|tsa|other states.{0,20}(?:officer|licen[cs]e))", re.I)),
    ("interop_vc", re.compile(r"\b(reciproc|web verif|employer|licensing board|sd-jwt|w3c)", re.I)),
]


def classify(text: str) -> list[str]:
    return [rid for rid, rx in RULES if rx.search(text)]


def intake(text: str, use_llm: bool, visitor: str = "") -> dict[str, Any]:
    ids = classify(text)
    if ids:
        return {"matches": ids, "source": "keyword rules"}
    if use_llm and llm.enabled():
        listing = "\n".join(f"{k}: {v['name']}" for k, v in data.REQS.items())
        try:
            reply = llm.chat(
                "Pick the single requirement id from the list that this policy sentence imposes. "
                "Answer with the id only, or none.",
                f"{listing}\n\nSentence: {text}", visitor, 8)
        except llm.LimitReached:
            return {"matches": [], "source": "no rule matched (free model limit reached)"}
        word = (reply.text.strip().split() or [""])[0].strip(".,:`'\"").lower() if reply else ""
        if word in data.REQS:
            return {"matches": [word], "source": llm.source_label(reply) + ", id checked against the list"}
        return {"matches": [], "source": "no rule matched; model answer not on the list"
                if reply else "no rule matched; no model answered"}
    return {"matches": [], "source": "no rule matched"}
