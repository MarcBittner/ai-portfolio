"""The common alternative, for comparison: hold any cut that holds a word from a list."""

import re

from .talks import DATA

TERMS = [line.strip() for line in (DATA / "risky_words.txt").read_text().splitlines()
         if line.strip() and not line.startswith("#")]
ANY = "|".join(re.escape(t) for t in sorted(TERMS, key=len, reverse=True))
PATTERN = re.compile(r"(?<![\w-])(" + ANY + r")(?![\w-])")


def risky(text: str) -> list[str]:
    return PATTERN.findall(text.lower().replace("’", "'"))
