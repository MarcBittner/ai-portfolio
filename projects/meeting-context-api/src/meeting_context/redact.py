"""Speaker-name redaction. It runs at ingest, before storage and before any model call."""
from __future__ import annotations

import re
import string

from .transcript import Line

GIVEN = ("Aaron Alex Amara Ana Andre Ben Carlos Chloe Dana Daniel Devon Elena Eli Emma Farah Grace Hana Imani Ivan Jada Jamal Jordan Kai Keisha Kevin Lena Leo Liam Lucia "
         "Marcus Maria Maya Miguel Mina Nadia Noah Nora Omar Priya Rafael Rosa Sam Sara Sofia Tariq Theo Tomas Vera Victor Wei Yara Zoe").split()
CONTACT = [("[email]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")), ("[phone]", re.compile(r"(?<![\w-])(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)"))]


def aliases(lines: list[Line]) -> dict[str, str]:
    """Map every name form (full, first, last) to one label per person."""
    table: dict[str, str] = {}
    speakers = list(dict.fromkeys(x.speaker for x in lines if x.speaker))
    for i, name in enumerate(speakers):
        label = f"Speaker {string.ascii_uppercase[i]}" if i < 26 else f"Speaker {i + 1}"
        for form in [name, *name.split()]:
            if len(form) > 1:
                table.setdefault(form, label)
    others = 0
    body = "\n".join(x.text for x in lines)
    for m in re.finditer(rf"\b((?:{'|'.join(GIVEN)}))(?: ([A-Z][a-z]+))?\b", body):
        first, last = m[1], m[2]
        if first in table:
            continue
        others += 1
        table[first] = f"Person {others}"
        if last and last not in ("Can", "Will", "Is", "And"):
            table[f"{first} {last}"] = table[last] = table[first]
    return table


def scrub(text: str, table: dict[str, str]) -> str:
    for label, rx in CONTACT:
        text = rx.sub(label, text)
    if not table:
        return text
    rx = re.compile(r"\b(" + "|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)) + r")\b", re.I)
    lowered = {k.lower(): v for k, v in table.items()}

    def sub(m: re.Match[str]) -> str:
        # Lower-case hits are ordinary words ("will", "grace period") unless the whole name was typed that way.
        return lowered[m[0].lower()] if m[0][0].isupper() else m[0]

    return rx.sub(sub, text)


def apply(lines: list[Line]) -> tuple[list[Line], int]:
    table = aliases(lines)
    out = [Line(x.n, x.ts, table.get(x.speaker, x.speaker), scrub(x.text, table)) for x in lines]
    return out, len(set(table.values()))
