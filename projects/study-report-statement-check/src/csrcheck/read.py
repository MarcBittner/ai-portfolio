"""Finds what a sentence claims: which number, for which result, which group and which statistic."""

import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from .tables import Tables

MINUS = str.maketrans({"−": "-", "–": "-", "‑": "-", "\u00a0": " ", "\u202f": " ", "·": "."})
COMPARATOR = re.compile(r"\b(versus|vs\.?|than|from|against|over|relative to|compared (?:with|to))\s+(?:(?:patients|those|participants|subjects)\s+)?(?:(?:with|in|for|on|among|receiving)\s+)?(?:the\s+)?$", re.IGNORECASE)
LABELS = re.compile(
    r"\b(?:weeks?|days?|months?|visits?|tables?|figures?|sections?|listings?|phase|study|part|version)\s+\d[\d.\-]*\b"
    r"|\b\d+-(?:week|day|month|year)s?\b|\b\d+(?:\.\d+)?\s*%\s*(?:ci|confidence intervals?)\b|\btype [12]\b|\b1:1(?::1)*\b", re.IGNORECASE)
NUMBER = re.compile(r"(?<![\w.])(?P<sign>-(?=\.?\d))?(?P<num>\d{1,3}(?:,\d{3})+|\d*\.\d+|\d+)(?P<pct>\s?%|\s+percent\b)?(?![\w]|\.\d)")
WORDS = {w: i for i, w in enumerate(["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"])} | {"zero": 0, "none": 0}
COUNTED = re.compile(r"\b(no|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?=(?:patient|participant|subject|death|event)s?\b)", re.IGNORECASE)
BELOW = re.compile(r"(?:<=?|≤|\bless than|\bbelow)\s*$", re.IGNORECASE)
ABOVE = re.compile(r"(?:>=?|≥|\bgreater than|\babove)\s*$", re.IGNORECASE)
PEOPLE = re.compile(r"\s*(?:\(|(?:patient|participant|subject|death|event|responder)s?\b|(?:in|with|on|of)\b)", re.IGNORECASE)


@dataclass
class Mention:
    start: int
    end: int
    name: str
    comparator: bool = False


@dataclass
class Number:
    start: int
    end: int
    text: str
    value: Decimal
    places: int
    stat: str  # a statistic, or "value" when only the words around it can tell
    below: bool = False
    above: bool = False
    measure: str | None = None
    arm: str | None = None
    why_not: str = ""


def plain(text: str) -> str:
    """Same length as the text, so that a position in one is a position in the other."""
    return text.translate(MINUS)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])|\n+", re.sub(r"[ \t\u00a0\u202f]+", " ", text).strip())
    out: list[str] = []
    for p in (p.strip() for p in parts):
        if out and re.search(r"\b(?:vs|e\.g|i\.e|approx|no|fig)\.$", out[-1], re.IGNORECASE):
            out[-1] += " " + p
        elif p:
            out.append(p)
    return out


@lru_cache(4096)
def _pattern(term: str) -> re.Pattern:
    return re.compile(r"(?<![\w])" + r"[\s-]+".join(re.escape(w) for w in term.split()) + r"(?![\w])")


def mentions(low: str, names: dict[str, list[str]]) -> list[Mention]:
    """The longest name wins, so 'serious adverse events' is not also 'adverse events'."""
    found: list[Mention] = []
    pairs = sorted(((t, k) for k, ts in names.items() for t in ts), key=lambda x: -len(x[0]))
    for term, key in pairs:
        for m in _pattern(term).finditer(low):
            if not any(m.start() < f.end and f.start < m.end() for f in found):
                found.append(Mention(m.start(), m.end(), key))
    return sorted(found, key=lambda m: m.start)


def arms_in(low: str, tables: Tables) -> list[Mention]:
    found = mentions(low, tables.names)
    for m in found:
        m.comparator = bool(COMPARATOR.search(low[: m.start]))
    return found


def _stat(low: str, m: re.Match, before: str, after: str) -> str:
    if re.search(r"\bp(?:[- ]?values?)?\s*(?:of|was|is|:)?\s*(?:[=<≤>≥]|<=|>=|below|less than|above|greater than)?\s*$", before):
        return "p"
    if m["pct"]:
        return "pct"
    if re.search(r"(?:\bse|standard errors?|\bsem)\s*(?:of|was|is|:|=)?\s*$", before):
        return "se"
    if re.search(r"(?:\bsd|standard deviations?)\s*(?:of|was|is|:|=)?\s*$", before):
        return "sd"
    if re.search(r"\bn\s*=\s*$", before) or re.search(r"\d\s*(?:/|of(?: the)?)\s*$", before):
        return "N"
    if re.search(r"(?:^|[.;,(]\s*)of (?:the |all )?$", before) and PEOPLE.match(after):
        return "N"
    if not m["sign"] and "." not in m["num"] and (re.match(r"\s*(?:/|of(?: the)?)\s*\d", after) or PEOPLE.match(after)):
        return "n"
    return "value"


def numbers(low: str, taken: list[Mention]) -> list[Number]:
    hidden = [(m.start, m.end) for m in taken] + [m.span() for m in LABELS.finditer(low)]
    out = []
    for m in NUMBER.finditer(low):
        if any(a < m.end() and m.start() < b for a, b in hidden):
            continue
        before = low[: m.start()]
        for a, b in hidden:  # a name between a number and its label must not lend its digits
            before = before[:a] + "·" * (min(b, len(before)) - a) + before[b:] if a < len(before) else before
        before = before[-80:]
        digits = m["num"].replace(",", "")
        value = Decimal(("-" if m["sign"] else "") + digits)
        out.append(Number(m.start(), m.end(), m[0].strip(), value, len(digits.partition(".")[2]), _stat(low, m, before, low[m.end():]),
                          bool(BELOW.search(before)), bool(ABOVE.search(before))))
    for m in COUNTED.finditer(low):
        out.append(Number(m.start(), m.end(1), m[1], Decimal(WORDS[m[1].lower()]), 0, "n"))
    out.sort(key=lambda n: n.start)
    _intervals(low, out)
    return out


def _intervals(low: str, found: list[Number]) -> None:
    for m in re.finditer(r"\bci\b|confidence intervals?", low):
        pair = [n for n in found if n.start >= m.end()][:2]
        if len(pair) == 2 and re.fullmatch(r"\s*(?:to|,|;|and)\s*", low[pair[0].end: pair[1].start]) and pair[0].start - m.end() < 30:
            pair[0].stat, pair[1].stat = "ci_low", "ci_high"


def nearest(low: str, n: Number, first: int, named: list[Mention]) -> Mention | None:
    """English names the group either before its numbers or after them. The first number in the sentence tells which."""
    if not named:
        return None
    before = [m for m in named if m.end <= n.start]
    after = [m for m in named if m.start >= n.end]
    if first >= named[0].start:
        return before[-1] if before else named[0]
    # Numbers after the name: '21.7% in the 100 mg group (26 of 120)' still belong to that name.
    opened = low.rfind("(", 0, n.start)
    if before and opened > low.rfind(")", 0, n.start):
        gap = low[before[-1].end: opened] if opened >= before[-1].end else "0"
        if len(gap) <= 25 and not re.search(r"\d", gap):
            return before[-1]
    return after[0] if after else before[-1]
