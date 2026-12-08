"""Replace personal data with placeholders before any model call; rehydrate afterwards."""

from __future__ import annotations

import re

PATTERNS = [
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("CARD", re.compile(r"\b(?:\d{4}[ -]?\d{6}[ -]?\d{5}|\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4})\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("PHONE", re.compile(r"\b\d{3}[-.]\d{3}[-.]\d{4}\b")),
]
LEAK = [p for _, p in PATTERNS]


class Vault:
    def __init__(self) -> None:
        self.forward: dict[str, str] = {}
        self.back: dict[str, str] = {}

    def token(self, kind: str, value: str) -> str:
        if value in self.forward:
            return self.forward[value]
        tok = f"[{kind}_{sum(1 for t in self.back if t.startswith(f'[{kind}_')) + 1}]"
        self.forward[value] = tok
        self.back[tok] = value
        return tok

    def redact(self, text: str, names: list[str] | None = None) -> str:
        for name in names or []:
            text = re.sub(re.escape(name), self.token("NAME", name), text, flags=re.I)
        for kind, pat in PATTERNS:
            text = pat.sub(lambda m, k=kind: self.token(k, m.group(0)), text)
        return text

    def restore(self, text: str) -> str:
        for tok, val in self.back.items():
            text = text.replace(tok, val)
        return text


def has_pii(text: str) -> bool:
    return any(p.search(text) for p in LEAK)
