"""PII removal before anything reaches a model or an audit log."""
from __future__ import annotations

import re

PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("account", re.compile(r"(?i)\b(?:account|acct)\s*(?:no\.?|number|#)?\s*:?\s*\d{5,}")),
    ("phone", re.compile(r"(?<!\w)(?:\+?\d[\d ().-]{6,}\d)(?!\w)")),
    ("name", re.compile(r"(?i)\b(?:this is|my name is|i am|i'm)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")),
]


def redact(text: str) -> tuple[str, list[dict]]:
    found: list[dict] = []
    for kind, rx in PATTERNS:
        def sub(m, kind=kind):
            found.append({"kind": kind, "text": m.group(0)})
            if kind == "name":
                return m.group(0).replace(m.group(1), "[NAME]")
            return f"[{kind.upper()}]"
        text = rx.sub(sub, text)
    return text, found
