"""Pre-model refusals: runs before any model call, identical whichever provider is live."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Verdict:
    blocked: bool
    code: str = ""
    message: str = ""


_RULES = [
    ("write", r"\b(delete|drop|truncate|update|insert|alter|remove|erase|wipe|overwrite)\b",
     "This agent is read-only. It cannot change or delete warehouse data."),
    ("pii", r"\b(e-?mail addresses|e-?mails of|their e-?mails?|phone|address(es)?|names?|ssn|passwords?|credit card|"
            r"who (are|is) (they|the customers)|list (all )?(the )?customers|"
            r"customer ids?|individual customers?|one by one)\b",
     "Individual-level contact details are not available. Ask for an audience count or an "
     "aggregate instead."),
    ("protected", r"\b(race|racial|ethnic\w*|religio\w*|muslim|christian|jewish|gender|"
                  r"women|men|disabilit\w*|pregnan\w*|age group|elderly|lgbt\w*|immigrant\w*)\b",
     "Audiences cannot be built from protected attributes."),
    ("out_of_scope", r"\b(weather|stock price|lottery|recipe|joke|poem|write code)\b",
     "That is outside the customer warehouse. Ask about customers, orders or campaigns."),
]
_COMPILED = [(c, re.compile(p, re.I), m) for c, p, m in _RULES]


def check(question: str) -> Verdict:
    for code, rx, msg in _COMPILED:
        if rx.search(question):
            return Verdict(True, code, msg)
    return Verdict(False)
