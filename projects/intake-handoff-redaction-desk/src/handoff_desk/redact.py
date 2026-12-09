"""Deterministic identifier masking. It runs before any model call; the model never sees the original note."""
from __future__ import annotations

import re
from dataclasses import dataclass

MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
CAP = r"[A-Z][a-z]+(?:['-][A-Z][a-z]+)?"
GIVEN = ("Aaliyah Aaron Alex Amara Ana Andre Ben Brianna Carlos Chloe Daniel Dana Delia Devon Elena Eli Emma Farah Grace Hana Imani Ivan Jada Jamal James Jordan Josh Kai Keisha Kevin "
         "Lena Leo Liam Lucia Marcus Maria Maya Miguel Mina Nadia Noah Nora Omar Priya Rafael Rosa Sam Sara Sofia Tariq Theo Tomas Vera Victor Wei Yara Zoe").split()

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"[\w.+-]+(?:@|\s?\(at\)\s?)[\w-]+(?:\.[\w-]+)+", re.I)),
    ("SSN", re.compile(r"\b\d{3}[- ]\d{2}[- ]\d{4}\b|(?<=SSN )\d{9}\b|(?<=SSN: )\d{9}\b")),
    ("MEMBER_ID", re.compile(r"\b(?:member(?:\s?id)?|subscriber(?:\s?id)?|policy|mrn|group)\s*(?:#|no\.?|number|is|:)?\s*[:#]?\s*((?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{4,})", re.I)),
    ("PHONE", re.compile(r"(?<![\w-])(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)|(?<![\w-])\d{3}[.-]\d{4}(?![\w-])")),
    ("DOB", re.compile(rf"\b(?:DOB|D\.O\.B\.|date of birth|born)\s*(?:is|on|:)?\s*(\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{4}}-\d\d-\d\d|{MONTH} \d{{1,2}},? \d{{4}})", re.I)),
    ("DATE", re.compile(rf"\b\d{{1,2}}/\d{{1,2}}/\d{{2,4}}\b|\b\d{{4}}-\d\d-\d\d\b|\b{MONTH} \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}\b")),
    ("ADDRESS", re.compile(r"\b\d{1,5} (?:[NSEW]\.? )?(?:[A-Z0-9][a-z0-9]+ ){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl)\b\.?(?:,? (?:Apt|Unit|#) ?\w+)?")),
    ("ZIP", re.compile(r"(?<=\b[A-Z]{2} )\d{5}(?:-\d{4})?\b|(?<=zip )\d{5}\b", re.I)),
]

NAME_CUES = [
    re.compile(rf"(?:(?i:patient|client|name|caller|referred by|emergency contact|guardian))\s*:\s*((?:Dr\. )?{CAP}(?: {CAP}){{0,2}})"),
    re.compile(rf"\b(?:Mr|Mrs|Ms|Mx|Dr)\.? ({CAP}(?: {CAP})?)"),
    re.compile(rf"\b(?:(?i:mom|mother|dad|father|sister|brother|partner|wife|husband|spoke with|goes by|ask for)),? ({CAP}(?: {CAP})?)"),
    re.compile(rf"\b((?:{'|'.join(GIVEN)})(?: {CAP})?)\b"),
]


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    kind: str
    value: str


def find(text: str) -> list[Span]:
    spans: list[Span] = []

    def add(a: int, b: int, kind: str) -> None:
        if all(b <= s.start or a >= s.end for s in spans):
            spans.append(Span(a, b, kind, text[a:b]))

    for kind, rx in PATTERNS:
        for m in rx.finditer(text):
            g = 1 if rx.groups else 0
            add(m.start(g), m.end(g), kind)
    names: set[str] = set()
    for rx in NAME_CUES:
        for m in rx.finditer(text):
            names.add(m.group(1).removeprefix("Dr. "))
    # A name found once is masked everywhere, including its bare first or last part.
    parts = {p for n in names for p in [n, *n.split()] if len(p) > 2}
    for part in sorted(parts, key=len, reverse=True):
        for m in re.finditer(rf"\b{re.escape(part)}\b", text):
            add(m.start(), m.end(), "NAME")
    return sorted(spans, key=lambda s: s.start)


def mask(text: str) -> tuple[str, list[Span]]:
    spans = find(text)
    numbers: dict[tuple[str, str], int] = {}
    out, last = [], 0
    for s in spans:
        key = (s.kind, s.value.lower())
        if key not in numbers:
            numbers[key] = 1 + sum(1 for k, _ in numbers if k == s.kind)
        out += [text[last:s.start], f"[{s.kind}_{numbers[key]}]"]
        last = s.end
    out.append(text[last:])
    return "".join(out), spans
