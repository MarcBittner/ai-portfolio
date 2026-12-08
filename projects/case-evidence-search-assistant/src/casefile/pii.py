"""Redaction before indexing. Same value -> same token across the whole case, so links survive."""

import hashlib
import re
from dataclasses import dataclass

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"\b(?P<v>[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")),
    ("SSN", re.compile(r"\b(?P<v>\d{3}-\d{2}-\d{4})\b")),
    ("PHONE", re.compile(r"(?<![\w-])(?P<v>(?:\(\d{3}\)\s?|\d{3}[-. ])\d{3}[-. ]\d{4})\b")),
    ("DOB", re.compile(r"\bDOB\s+(?P<v>\d{2}/\d{2}/\d{4})")),
    ("HOME_ADDRESS", re.compile(
        r"\b(?:lives|resides) at (?P<v>\d{1,5}(?: [A-Z][a-z]+){1,3})")),
]
SALT = "casefile-demo-salt"


@dataclass(frozen=True)
class Redaction:
    doc: str
    page: int
    type: str
    token: str
    start: int
    end: int
    digest: str


class Redactor:
    def __init__(self) -> None:
        self._tokens: dict[tuple[str, str], str] = {}
        self._counts: dict[str, int] = {}

    def _token(self, kind: str, value: str) -> str:
        key = (kind, value)
        if key not in self._tokens:
            self._counts[kind] = self._counts.get(kind, 0) + 1
            self._tokens[key] = f"[{kind}-{self._counts[kind]}]"
        return self._tokens[key]

    def redact(self, doc: str, page: int, text: str) -> tuple[str, list[Redaction]]:
        hits: list[tuple[int, int, str]] = []
        for kind, pat in PATTERNS:
            for m in pat.finditer(text):
                s, e = m.span("v")
                if not any(s < he and e > hs for hs, he, _ in hits):
                    hits.append((s, e, kind))
        hits.sort()
        out: list[str] = []
        records: list[Redaction] = []
        pos = 0
        shift = 0
        for s, e, kind in hits:
            token = self._token(kind, text[s:e])
            out.append(text[pos:s])
            out.append(token)
            start = s + shift
            records.append(Redaction(
                doc, page, kind, token, start, start + len(token),
                hashlib.sha256((SALT + text[s:e]).encode()).hexdigest()[:16],
            ))
            shift += len(token) - (e - s)
            pos = e
        out.append(text[pos:])
        return "".join(out), records
