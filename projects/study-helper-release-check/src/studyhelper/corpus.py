"""The approved text, and the only test of whether a quote is really in it."""

import difflib
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"


def load(name):
    return json.loads((DATA / name).read_text())


SECTIONS = {s["id"]: s for s in load("guidelines_fy2027.json")}
PREVIOUS = {s["id"]: s for s in load("guidelines_fy2026.json")}
MIN_QUOTE = 20


def has_quote(section, quote):
    """Letter by letter: no folding of case, spaces or punctuation."""
    return section in SECTIONS and len(quote) >= MIN_QUOTE and quote in SECTIONS[section]["text"]


def last_year(section, quote):
    """None when last year's section carries the same words, else its nearest sentence."""
    old = PREVIOUS[section]["text"]
    if quote in old:
        return None
    return difflib.get_close_matches(sentences(quote)[0], sentences(old), n=1, cutoff=0)[0]


def sentences(text):
    """Slices of the text itself, so every sentence can be looked up again."""
    cuts = [0]
    for match in re.finditer(r"(?<!i\.e)(?<!e\.g)(?<!See Section I)(?<![A-Z])[.!?][”\"]?\s+(?=[A-Z“])", text):
        cuts.append(match.end())
    cuts.append(len(text))
    return [text[a:b].strip() for a, b in zip(cuts, cuts[1:], strict=False) if text[a:b].strip()]
