"""Minimum-necessary redaction: what a model may see of a call transcript. Known identifiers plus pattern fallbacks for pasted text."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .speech import digit_word_runs

_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def spoken_dob(iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{_MONTHS[m - 1]} {_ordinal(d)}, {y}"


def dob_forms(iso: str) -> list[str]:
    y, m, d = (int(x) for x in iso.split("-"))
    mon = _MONTHS[m - 1]
    return [f"{m:02d}/{d:02d}/{y}", f"{m}/{d}/{y}", iso, f"{mon} {_ordinal(d)}, {y}", f"{mon} {d}, {y}", f"{mon} {_ordinal(d)} {y}"]


def _flex(value: str) -> str:
    """Regex matching `value` with optional spaces or dashes between characters (spelled-out ids)."""
    chars = [re.escape(c) for c in re.sub(r"[\s-]", "", value)]
    return r"(?<![A-Za-z0-9])" + r"[\s-]?".join(chars) + r"(?![A-Za-z0-9])"


def known_phi(patient: dict[str, str] | None, claim_number: str = "", npi: str = "") -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if patient:
        out.append(("MEMBER_ID", _flex(patient["member_id"])))
        for f in dob_forms(patient["dob"]):
            out.append(("DOB", re.escape(f)))
        parts = patient["name"].split()
        out.append(("NAME", re.escape(patient["name"])))
        out += [("NAME", rf"\b{re.escape(p)}\b") for p in parts]
    if claim_number:
        out.append(("CLAIM", _flex(claim_number)))
    if npi:
        out.append(("NPI", _flex(npi)))
    return out


_CUE_DOB = r"(?i:(?:born|birth|dob|date of birth)\s*(?:is|was|:)?\s*)"
_PATTERNS: list[tuple[str, str, str]] = [
    ("SSN", "", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("SSN", r"(?i:(?:last (?:four|4)|social security(?: number)?)[^.,;\n]{0,25}?)", r"\b\d{4}\b"),
    ("PHONE", "", r"\(?\b\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    ("DOB", _CUE_DOB, r"\b\d{1,2}/\d{1,2}/(?:19|20)\d{2}\b"),
    ("DOB", _CUE_DOB, r"(?i:\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?,?\s+(?:19|20)\d{2}\b)"),
    ("MEMBER_ID", "", r"\b[A-Z]{3}\d{8,10}\b"),
    ("NAME", r"(?i:\b(?:patient|member|named)\s+)(?:(?:Mr|Ms|Mrs)\.?\s+)?", r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+"),
]
_CTX = re.compile(r"(?i)\bref|confirmation|authorization")


def redact(text: str, patient: dict[str, str] | None = None, claim_number: str = "", npi: str = "", spoken_runs: bool = True) -> dict[str, Any]:
    counts: Counter[str] = Counter()

    def sub(rx: str, label: str, flags: int = 0) -> None:
        nonlocal text

        def rep(m: re.Match[str]) -> str:
            counts[label] += 1
            return f"[{label}]"
        text = re.sub(rx, rep, text, flags=flags)

    for label, rx in known_phi(patient, claim_number, npi):
        sub(rx, label, re.I)
    for label, pre, core in _PATTERNS:
        if pre:
            def rep_cue(m: re.Match[str], lb: str = label) -> str:
                counts[lb] += 1
                return m.group(1) + f"[{lb}]"
            text = re.sub(f"({pre})({core})", rep_cue, text)
        else:
            sub(core, label)
    if spoken_runs:
        for s, e in reversed(digit_word_runs(text, 6)):
            if _CTX.search(text[max(0, s - 40):s]):
                continue
            counts["ID_RUN"] += 1
            text = text[:s] + "[ID]" + text[e:]
    text = _spelled_runs(text, counts)
    return {"text": text, "counts": dict(counts), "total": sum(counts.values())}


def _spelled_runs(text: str, counts: Counter[str]) -> str:
    """Letters and digits read out one by one ('C M U 9 0 0 2 1 4 5 6') unless they follow a reference/auth cue."""
    def rep(m: re.Match[str]) -> str:
        if _CTX.search(text[max(0, m.start() - 40):m.start()]):
            return m.group()
        counts["ID_RUN"] += 1
        return "[ID]"
    return re.sub(r"(?<![\w\[])(?:[A-Za-z0-9] ){7,}[A-Za-z0-9](?![\w\]])", rep, text)


def leaks(redacted: str, patient: dict[str, str], claim_number: str = "") -> list[str]:
    flat = re.sub(r"[\s-]", "", redacted).lower()
    needles = [patient["member_id"], *patient["name"].split(), patient["name"], *dob_forms(patient["dob"])]
    if claim_number:
        needles.append(claim_number)
    return [n for n in needles if re.sub(r"[\s-]", "", n).lower() in flat]
