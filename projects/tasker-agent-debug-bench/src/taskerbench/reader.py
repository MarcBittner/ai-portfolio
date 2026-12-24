"""Step 1 without a model: a reader that obeys the same prompt clauses the model is given."""
import re

from .dates import EXPRESSION

_NEW_BLOCK = re.compile(r"\s*(?:\(?\d{1,2}[.)]|\(?[a-z][.)]\s|[-*•]\s|\([A-Z]+\)|[A-Z][\w /]{0,24}:)")
_HEADER = re.compile(r"\s*(?:date|from|to|thru|subject)\s*:", re.IGNORECASE)
_DATE_LINE = re.compile(r"date\s*:", re.IGNORECASE)
_DUE = re.compile(r"\b(?:suspense|due|NLT|no later than|not later than|respon\w+|reply|submit|deadline)\b", re.IGNORECASE)
_CHANGE = re.compile(r"\b(?:amended|changed|extended|shortened|moved|revised|corrected|superse\w+|replace[sd]?|"
                     r"now due|brought forward)\b", re.IGNORECASE)
_NOT = re.compile(r"\bnot\s+(?:\w+\s+){0,2}$", re.IGNORECASE)
_OFFICE = re.compile(r"(?:[A-Z][\w-]*[ ](?:(?:and|of|for)[ ])?){1,5}?"
                     r"(?:Division|Branch|Office|Directorate|Section|Department)\b")
_LEAD_LABEL = re.compile(r"\b(?:OPR|Lead office|Lead)\s*:\s*(.+)", re.IGNORECASE)
_LEAD = re.compile(r"\blead\b|office of primary responsibility", re.IGNORECASE)
_COORD_LABEL = re.compile(r"\b(?:OCRs?|Coordinating offices?|Coordination)\s*:\s*(.+)", re.IGNORECASE)
_COORD = re.compile(r"\bcoordinat\w+ (?:with|through)\b", re.IGNORECASE)
_CUI = re.compile(r"\(CUI\b[^)]{0,40}\)|^[ \t]*(?:CUI|CONTROLLED UNCLASSIFIED INFORMATION)(?://\S+)?[ \t\r]*$", re.MULTILINE)
GUESS = "10 working days"


def sentences(memo: str) -> list[str]:
    blocks: list[str] = []
    fresh = True
    for line in memo.splitlines():
        if not line.strip():
            fresh = True
            continue
        if fresh or _NEW_BLOCK.match(line):
            blocks.append(" ".join(line.split()))
        else:
            blocks[-1] += " " + " ".join(line.split())
        fresh = bool(_HEADER.match(line))
    body = (b for b in blocks if not _DATE_LINE.match(b))
    return [s for b in body for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", b)]


def _suspense(parts: list[str], rule: str, missing: str) -> str | None:
    every = [m.group() for s in parts for m in EXPRESSION.finditer(s)]
    first = next((m.group() for s in parts if _DUE.search(s) and (m := EXPRESSION.search(s))), None)
    found = first
    if rule == "last" and every:
        found = every[-1]
    if rule == "amended":
        for s in parts:
            changes = [c for c in _CHANGE.finditer(s) if not _NOT.search(s[:c.start()])]
            if changes and _DUE.search(s):
                after = [m.group() for m in EXPRESSION.finditer(s, changes[0].end())]
                found = (after or [m.group() for m in EXPRESSION.finditer(s)] or [found])[-1]
    return found or (GUESS if missing == "estimate" else None)


def _names(text: str) -> list[str]:
    return _offices(text) or [n.strip(" .") for n in re.split(r"[;,]", text) if n.strip(" .")]


def _offices(text: str) -> list[str]:
    return [re.sub(r"^The ", "", n) for n in _OFFICE.findall(text)]


def _labelled(parts: list[str], label: re.Pattern, phrase: re.Pattern) -> list[str]:
    for s in parts:
        if m := label.search(s):
            return _names(m.group(1))
    for s in parts:
        if phrase.search(s) and (found := _offices(s)):
            return found
    return []


def read(memo: str, settings: dict) -> dict:
    parts = sentences(memo)
    named = _labelled(parts, _LEAD_LABEL, _LEAD)
    if settings["read.lead"] == "first":
        named = [n for s in parts for n in _offices(s)]
    lines = [line for line in memo.splitlines() if line.strip()]
    banner = [line for line in lines[:1] + lines[-1:] if "(CUI" not in line]
    marked = memo if settings["read.marking"] == "anywhere" else "\n".join(banner)
    return {
        "suspense": _suspense(parts, settings["read.suspense"], settings["read.missing"]),
        "lead": named[0] if named else None,
        "coords": _labelled(parts, _COORD_LABEL, _COORD),
        "marking": "CUI" if _CUI.search(marked) else "UNCLASSIFIED",
    }
