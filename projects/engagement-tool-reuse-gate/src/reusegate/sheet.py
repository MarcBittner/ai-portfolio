"""The engagement sheet: what belongs to the client and what the contract allows."""

import re
from dataclasses import dataclass, field

from . import numbers

TERMS = ("free", "ask", "never")
KEYS = ("client", "alias", "code", "person", "fact", "source", "terms")


class SheetError(ValueError):
    """The message is written for the person who typed the sheet."""


@dataclass
class Client:
    name: str = ""
    aliases: list[str] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)
    people: list[str] = field(default_factory=list)
    facts: list[tuple[str, numbers.Figure]] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    terms: str = "ask"


def parse(sheet: str) -> Client:
    c = Client()
    for n, line in enumerate(sheet.splitlines(), 1):
        if not line.strip():
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key not in KEYS:
            raise SheetError(f'Line {n}: "{key[:30]}" is not a word the sheet knows. Use {", ".join(KEYS)}.')
        if not value:
            raise SheetError(f"Line {n}: nothing stands after {key}.")
        if key == "client":
            c.name = value
        elif key == "terms":
            if value.lower() not in TERMS:
                raise SheetError(f"Line {n}: terms must be free, ask or never.")
            c.terms = value.lower()
        elif key == "fact":
            label, _, figure = value.partition("=")
            got = numbers.read(figure)
            if not label.strip() or len(got) != 1:
                raise SheetError(f'Line {n}: write a fact as "fact: revenue = $412.6m".')
            c.facts.append((label.strip(), got[0]))
        else:
            {"alias": c.aliases, "code": c.codes, "person": c.people, "source": c.sources}[key].append(value)
    if not re.search(r"\w", c.name):
        raise SheetError("The sheet needs a line that begins with client:")
    if len(c.facts) > 40:
        raise SheetError("The sheet has more than 40 facts.")
    return c
