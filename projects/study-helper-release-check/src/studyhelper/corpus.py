"""The approved text, and the only test of whether a quote is really in it."""

import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"


def load(name):
    return json.loads((DATA / name).read_text())


SECTIONS = {s["id"]: s for s in load("guidelines_fy2027.json")}
PREVIOUS = load("pages_fy2025.json")["text"]
MIN_QUOTE = 20


def has_quote(section, quote):
    """Letter by letter: no folding of case, spaces or punctuation."""
    return section in SECTIONS and len(quote) >= MIN_QUOTE and quote in SECTIONS[section]["text"]


def previous_year(quote):
    return "same" if quote in PREVIOUS else "not in those pages"


def sentences(text):
    """Slices of the text itself, so every sentence can be looked up again."""
    cuts = [0]
    for match in re.finditer(r"(?<!i\.e)(?<!e\.g)(?<!See Section I)(?<![A-Z])[.!?][”\"]?\s+(?=[A-Z“])", text):
        cuts.append(match.end())
    cuts.append(len(text))
    return [text[a:b].strip() for a, b in zip(cuts, cuts[1:], strict=False) if text[a:b].strip()]
