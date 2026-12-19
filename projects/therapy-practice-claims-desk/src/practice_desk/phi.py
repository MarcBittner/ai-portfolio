"""Identifier masking applied in code before any text reaches a model. The mapping is never sent to the model."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")),
    ("MEMBER_ID", re.compile(r"\b[A-Z]{2,4}\d{6,12}\b")),
    ("DATE", re.compile(rf"\b(?:(?:{MONTHS})\.? \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}|\d{{1,2}}/\d{{1,2}}/\d{{2,4}}|\d{{4}}-\d{{2}}-\d{{2}})\b")),
    ("ADDRESS", re.compile(r"\b\d{1,5} [A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)? (?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd|Court|Ct)\b\.?")),
]
ZIP = ("ZIP", re.compile(r"(?<!\d)\d{5}(?:-\d{4})?(?!\d)"))
RELATION_CUE = re.compile(
    r"\b(?:my|his|her|their|our) (?:sister|brother|mom|mother|dad|father|wife|husband|partner|girlfriend|boyfriend|son|daughter|"
    r"roommate|boss|manager|friend|aunt|uncle|grandmother|grandfather|neighbor|teacher) ([A-Z][a-z]{2,})\b")


@dataclass
class Redaction:
    text: str
    mapping: dict[str, str] = field(default_factory=dict)
    alias: dict[str, str] = field(default_factory=dict)

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for tok in self.mapping:
            kind = tok.strip("[]").rsplit("_", 1)[0]
            out[kind] = out.get(kind, 0) + 1
        return out


class _Tokens:
    def __init__(self):
        self.by_value: dict[str, str] = {}
        self.mapping: dict[str, str] = {}
        self.n: dict[str, int] = {}
        self.alias: dict[str, str] = {}

    def token(self, kind: str, value: str, canonical: str | None = None) -> str:
        key = (canonical or value).lower()
        if key in self.by_value:
            self.alias[value.lower()] = self.by_value[key]
            return self.by_value[key]
        self.n[kind] = self.n.get(kind, 0) + 1
        tok = f"[{kind}_{self.n[kind]}]"
        self.by_value[key] = tok
        self.alias[value.lower()] = tok
        self.mapping[tok] = canonical or value
        return tok


def _sub_names(text: str, names: list[str], kind: str, toks: _Tokens, canonical: str | None = None) -> str:
    for name in sorted({n for n in names if n}, key=len, reverse=True):
        rx = re.compile(rf"(?<![\w]){re.escape(name)}(?![\w])", re.I)
        text = rx.sub(lambda m, name=name: toks.token(kind, m.group(0), canonical or name), text)
    return text


def _patterns(text: str, patterns: list, toks: _Tokens) -> str:
    for kind, rx in patterns:
        def sub(m: re.Match, kind=kind) -> str:
            return toks.token(kind, m.group(0))
        text = rx.sub(sub, text)
    return text


def redact(text: str, roster: dict) -> Redaction:
    """roster: client {first,last,nick[]}, people[], orgs[], places[], clinicians[]."""
    toks = _Tokens()
    text = _patterns(text, PATTERNS, toks)
    c = roster.get("client", {})
    full = f"{c.get('first', '')} {c.get('last', '')}".strip()
    if full:
        text = _sub_names(text, [full], "CLIENT", toks, canonical=full)
    for n in [c.get("first", ""), c.get("last", ""), *c.get("nick", [])]:
        if n:
            text = _sub_names(text, [n], "CLIENT", toks, canonical=full)
    for p in roster.get("people", []):
        text = _sub_names(text, [p], "PERSON", toks)
    for o in roster.get("orgs", []):
        text = _sub_names(text, [o], "ORG", toks)
    for p in roster.get("places", []):
        text = _sub_names(text, [p], "PLACE", toks)
    for n in roster.get("clinicians", []):
        text = _sub_names(text, [n], "CLINICIAN", toks)

    def cue(m: re.Match) -> str:
        name = m.group(1)
        if name.startswith("["):
            return m.group(0)
        return m.group(0).replace(name, toks.token("PERSON", name))

    text = RELATION_CUE.sub(cue, text)
    text = _patterns(text, [ZIP], toks)
    return Redaction(text, toks.mapping, toks.alias)


def restore(text: str, mapping: dict[str, str]) -> str:
    for tok in sorted(mapping, key=len, reverse=True):
        text = text.replace(tok, mapping[tok])
    return text


def leaks(text: str, mapping: dict[str, str]) -> list[str]:
    """Original identifier values still present in text (case-insensitive)."""
    low = text.lower()
    return [v for v in mapping.values() if v.lower() in low]


def segments(raw: str, alias: dict[str, str]) -> list[dict]:
    """Split the raw transcript into plain and masked pieces so the page can show what was masked."""
    if not alias:
        return [{"t": raw}]
    rx = re.compile("|".join(re.escape(a) for a in sorted(alias, key=len, reverse=True)), re.I)
    out, pos = [], 0
    for m in rx.finditer(raw):
        if m.start() > pos:
            out.append({"t": raw[pos:m.start()]})
        out.append({"t": m.group(0), "tok": alias[m.group(0).lower()]})
        pos = m.end()
    if pos < len(raw):
        out.append({"t": raw[pos:]})
    return out
