"""A promise of returns is held for a person whatever surrounds it. Word patterns only: a promise
worded in another way gets past them."""

import re

RULES = [
    ("It says a return is guaranteed.", r"(?<!no )(?<!not )(?<!never )\bguarantee(s|d)?\b"),
    ("It tells the listener their money will double or triple.", r"\b(double|triple) your money\b"),
    ("It tells the listener what their money will do.",
     r"\b(you|your money|investors?)\b[^.?!]*?(\bwill\b|'ll\b|\bgoing to\b)[^.?!]*?"
     r"\b(double|triple|earn|make|return|money back)\b"),
    ("It says the listener cannot lose.", r"\byou (cannot|can't|will never|won't) lose\b"),
]


def promise_rule(text: str) -> str | None:
    plain = text.lower().replace("’", "'")
    return next((name for name, pattern in RULES if re.search(pattern, plain)), None)
