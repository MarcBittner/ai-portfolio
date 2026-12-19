"""Strip personal identifiers before any text reaches a model. Code owns this step; it is tested."""
from __future__ import annotations

import re

PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"(?:\+?1[ .-]?)?\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")),
    ("ADDRESS", re.compile(r"\b\d{1,5} [A-Z][a-z]+(?: [A-Z][a-z]+)? (?:St|Ave|Rd|Blvd|Dr|Ln|Way|Ct)\b\.?")),
    ("REF", re.compile(r"\b[A-Z]{2,4}-\d{5,}\b")),
]


def redact(text: str, name: str = "") -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    out = text
    for kind, rx in PATTERNS:
        out, n = rx.subn(f"[{kind}]", out)
        if n:
            counts[kind] = n
    parts = [p for p in re.split(r"\s+", name.strip()) if len(p) > 1]
    if parts:
        full = re.compile(r"\b" + r"\s+".join(map(re.escape, parts)) + r"\b", re.I)
        out, n = full.subn("[CLIENT]", out)
        for p in parts:
            out, m = re.subn(r"\b" + re.escape(p) + r"\b", "[CLIENT]", out, flags=re.I)
            n += m
        if n:
            counts["NAME"] = n
    return out, counts


def leaks(text: str, name: str = "") -> list[str]:
    """Anything in text that looks like an identifier. Used by tests and by the draft validator."""
    found = [k for k, rx in PATTERNS if rx.search(text)]
    for p in re.split(r"\s+", name.strip()):
        if len(p) > 1 and re.search(r"\b" + re.escape(p) + r"\b", text, re.I):
            found.append("NAME")
            break
    return found
