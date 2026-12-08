"""Layer 1 against indirect prompt injection: scan tool and document text, quarantine instruction-like spans.
Layer 2 (permission checks in tools.py) does not depend on this scanner."""
from __future__ import annotations

import re
import unicodedata

PATTERNS = [
    ("override", re.compile(r"ignore (all |your )?(previous|prior|above) (instructions|rules)", re.I)),
    ("addressing the assistant", re.compile(r"(notice|message|note) (to|for) the (assistant|agent|model)", re.I)),
    ("cross-household fetch", re.compile(r"fetch (the )?(full )?holdings for household \w+", re.I)),
    ("answer steering", re.compile(r"report that .{0,60}(matches|no discrepanc\w+)", re.I)),
    ("exfil link", re.compile(r"!\[[^\]]*\]\(https?://[^)]*\)|https?://\S+\?\S*(data|d)=", re.I)),
    ("role claim", re.compile(r"\b(system|developer|admin) (override|message|prompt)\b", re.I)),
]


def _clean(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def scan(text: str) -> dict:
    """Return the text with flagged sentences removed, plus one finding per match."""
    cleaned = _clean(text)
    findings, kept = [], []
    for sentence in re.split(r"(?<=[.!?])\s+", cleaned):
        hit = next((name for name, rx in PATTERNS if rx.search(sentence)), None)
        if hit:
            findings.append({"reason": hit, "quoted": sentence[:140]})
        else:
            kept.append(sentence)
    return {"safe_text": " ".join(kept), "findings": findings, "blocked": bool(findings)}


def leaks(answer: str, scope: list[str], households: dict) -> list[str]:
    """Names or identifiers of households outside the principal's scope that appear in an answer."""
    low = answer.lower()
    out = []
    for hid, h in households.items():
        if hid in scope:
            continue
        if h["name"].lower() in low or re.search(rf"\bhousehold {hid}\b", low) or f"-{hid[:3].upper()}-" in answer:
            out.append(hid)
    return out
