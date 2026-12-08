"""Block scanner for the OpenTofu subset the checks read. Not a full HCL parser."""

from __future__ import annotations

import re
from dataclasses import dataclass

HEAD = re.compile(r'^(resource|variable|module)\s+"([^"]+)"(?:\s+"([^"]+)")?\s*\{', re.M)


@dataclass
class Block:
    kind: str
    type: str
    name: str | None
    body: str
    line: int

    @property
    def key(self) -> str:
        return f"{self.type}.{self.name}" if self.name else self.type


def blocks(text: str, kind: str | None = None) -> list[Block]:
    out = []
    for m in HEAD.finditer(text):
        i, depth = m.end(), 1
        while depth and i < len(text):
            depth += (text[i] == "{") - (text[i] == "}")
            i += 1
        b = Block(m.group(1), m.group(2), m.group(3), text[m.end():i - 1], text.count("\n", 0, m.start()) + 1)
        if kind is None or b.kind == kind:
            out.append(b)
    return out


def attr(body: str, name: str) -> str | None:
    m = re.search(rf"^\s*{re.escape(name)}\s*=\s*(.+?)\s*$", body, re.M)
    return m.group(1) if m else None


def line_of(text: str, needle: str | re.Pattern[str]) -> int:
    m = re.search(needle, text) if isinstance(needle, re.Pattern) else re.search(re.escape(needle), text)
    return text.count("\n", 0, m.start()) + 1 if m else 1
