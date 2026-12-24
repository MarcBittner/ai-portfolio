"""The engagement sheet: what belongs to the client and what the contract allows."""

import re
import unicodedata
from dataclasses import dataclass, field

from . import numbers

TERMS = ("free", "ask", "never")
RUN = 8  # words in a row that count as a copy of a source
KEYS = ("client", "alias", "code", "person", "fact", "source", "terms")


def fold(text: str) -> str:
    """The text without accents and curly apostrophes, with every character still in its place."""
    return "".join("'" if c in "\u2018\u2019" else unicodedata.normalize("NFKD", c)[0] for c in text)


def words(text: str) -> list[re.Match]:
    return list(re.finditer(r"[^\W_]+(?:'[^\W_]+)*", text))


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
        if not value and key == "client":
            raise SheetError(f"Line {n}: write the name of the client after client: in the engagement sheet.")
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
            if not numbers.slug(label) or len(got) != 1:
                raise SheetError(f'Line {n}: write a fact as "fact: revenue = $412.6m".')
            c.facts.append((label.strip(), got[0]))
        elif key == "source" and len(words(fold(value))) < RUN:
            raise SheetError(f"Line {n}: a source needs at least {RUN} words. Shorter ones match by chance.")
        else:
            {"alias": c.aliases, "code": c.codes, "person": c.people, "source": c.sources}[key].append(value)
    if not re.search(r"\w", c.name):
        raise SheetError("The sheet needs a line that begins with client:")
    if len(c.facts) > 40:
        raise SheetError("The sheet has more than 40 facts.")
    return c
