"""Code checks what the model says: the quoted words must stand on that page, and be read clearly."""

import re
from dataclasses import dataclass
from datetime import date

from claimtrace.pages import Page, Word
from claimtrace.rules import FIELDS, TYPES, cents

MIN_CONF = 75
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
_LONG_DATE = re.compile(rf"\b({'|'.join(m[:3] for m in MONTHS)})[a-z]*\.?\s+(\d{{1,2}}),?\s+(\d{{4}})\b", re.IGNORECASE)
_SHORT_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_AMOUNT = re.compile(r"(?<![\d.,])\$?(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})(?![\d])")
_NEGATIVE = re.compile(r"\b(no|not|none|without)\b", re.IGNORECASE)


@dataclass
class Fact:
    field: str
    value: str | None = None
    state: str = "open"  # read | open | confirmed | changed | derived
    why: str = "The reading software did not give this fact."
    page: int | None = None
    box: tuple[float, float, float, float] | None = None
    quote: str = ""


def _plain(text: str) -> str:
    return text.strip(".,;:!?()'\"|").lower()


def _places(page: Page, quote: str) -> list[list[Word]]:
    """Every run of words on the page that reads like the quote."""
    wanted = [t for t in map(_plain, quote.split()) if t]
    words = [w for w in page.words if _plain(w.text)]
    found = []
    for start in range(len(words) - len(wanted) + 1 if wanted else 0):
        run = words[start:start + len(wanted)]
        if [_plain(w.text) for w in run] == wanted:
            found.append(run)
    return found


def _box(words: list[Word]) -> tuple[float, float, float, float]:
    return (min(w.box[0] for w in words), min(w.box[1] for w in words),
            max(w.box[2] for w in words), max(w.box[3] for w in words))


def _nearest(page: Page, quote: str) -> tuple[float, float, float, float] | None:
    """The line that shares the most beginnings of words with the quote, so a person has something to look at."""
    wanted = {_plain(t)[:4] for t in quote.split()} - {""}
    lines: dict[int, list[Word]] = {}
    for word in page.words:
        lines.setdefault(word.line, []).append(word)
    best = max(lines.values(), key=lambda run: len(wanted & {_plain(w.text)[:4] for w in run}), default=[])
    return _box(best) if wanted & {_plain(w.text)[:4] for w in best} else None


def _day(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _spans(kind: str, text: str, value: str) -> list[tuple[int, int]]:
    """Where in the text the value is written."""
    if kind == "date":
        found = [(m, _day(int(m[3]), [x[:3] for x in MONTHS].index(m[1].lower()) + 1, int(m[2])))
                 for m in _LONG_DATE.finditer(text)]
        found += [(m, _day(int(m[3]), int(m[1]), int(m[2]))) for m in _SHORT_DATE.finditer(text)]
        found += [(m, _day(int(m[1]), int(m[2]), int(m[3]))) for m in _ISO_DATE.finditer(text)]
        return [m.span() for m, read in found if read == value]
    try:
        wanted = cents(value)
    except ValueError:
        return []
    return [m.span() for m in _AMOUNT.finditer(text) if cents(f"{m[1]}.{m[2]}") == wanted]


def _value_words(kind: str, run: list[Word], value: str) -> list[Word]:
    """The words that carry the value; all of them for a yes or no."""
    if kind == "yesno":
        says_no = bool(_NEGATIVE.search(" ".join(w.text for w in run)))
        return run if value == ("no" if says_no else "yes") else []
    text, ranges = "", []
    for word in run:
        ranges.append((len(text), len(text) + len(word.text)))
        text += word.text + " "
    spans = _spans(kind, text, value)
    if not spans:
        return []
    start, end = spans[-1]
    return [word for word, (a, b) in zip(run, ranges) if a < end and b > start]


def _check(name: str, item: dict, pages: list[Page], taken: list) -> Fact:
    number, quote, value = item.get("page"), item.get("quote"), item.get("value")
    if not isinstance(number, int) or not 1 <= number <= len(pages) or not isinstance(quote, str):
        return Fact(name, why="The answer named no page and no words.")
    runs = [r for r in _places(pages[number - 1], quote[:300]) if (number, _box(r)) not in taken]
    if not runs:
        return Fact(name, why="The quoted words are not on that page.", page=number,
                    box=_nearest(pages[number - 1], quote[:300]), quote=quote[:300])
    run = runs[0]
    fact = Fact(name, page=number, box=_box(run), quote=quote[:300])
    if name.startswith("charge_"):
        taken.append((number, fact.box))
    if value is None:
        fact.why = "The value on this line could not be read."
        return fact
    carried = _value_words(TYPES[name], run, str(value))
    if not carried:
        fact.why = "The value is not in the quoted text."
    elif min(w.conf for w in carried) < MIN_CONF:
        fact.why = f"The OCR is unsure of these words ({min(w.conf for w in carried):.0f} of 100)."
    else:
        fact.value, fact.state, fact.why = str(value), "read", ""
    return fact


def same_purchase(first: Fact, second: Fact) -> Fact:
    fact = Fact("same_purchase", why="Both charge lines are needed first.", page=second.page, box=second.box)
    if first.value is not None and second.value is not None:
        alike = [_plain(t) for t in first.quote.split()] == [_plain(t) for t in second.quote.split()]
        fact.value, fact.state, fact.why = "yes" if alike else "no", "derived", ""
        fact.quote = "date, shop and amount compared by code"
    return fact


def verify(kind: str, answer: dict, pages: list[Page]) -> dict[str, Fact]:
    items = answer.get("facts") if isinstance(answer, dict) else None
    items = {i["field"]: i for i in items if isinstance(i, dict) and isinstance(i.get("field"), str)} \
        if isinstance(items, list) else {}
    taken: list = []
    facts = {}
    for name in FIELDS[kind]:
        if name == "same_purchase":
            continue
        facts[name] = _check(name, items[name], pages, taken) if name in items else Fact(name)
    if kind == "card":
        facts["same_purchase"] = same_purchase(facts["charge_first"], facts["charge_second"])
    return {name: facts[name] for name in FIELDS[kind]}
