"""Takes identifiers out of note text, then looks a second time with softer eyes.

Removal is exact, so it never rewrites medicine. The second look is fuzzy, so it can be wrong: it only
stops the release and leaves the decision to a person.
"""

import itertools
import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|"
         r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?")


@dataclass(frozen=True)
class Person:
    key: str
    first: str = ""
    last: str = ""
    born: date | None = None


@dataclass(frozen=True)
class DateRule:
    """shifted: same offset for all dates of a patient. year: year only. offset: days since diagnosis."""

    mode: str
    shift: int = 0
    anchor: date | None = None

    def text(self, day: date) -> str:
        if self.mode == "shifted":
            return (day + timedelta(days=self.shift)).isoformat()
        if self.mode == "year":
            return str(day.year)
        return f"[day {(day - self.anchor).days}]" if self.anchor else "[DATE]"


class Roster:
    def __init__(self, people: list[Person]):
        # Shorter surnames are too often plain words to stop a release for.
        self.surnames = {p.last for p in people if len(p.last) >= 6}
        self.keys = {p.key.lower() for p in people}
        self.digits = {d for p in people if len(d := re.sub(r"\D", "", p.key)) >= 6 and d == p.key}
        self.pairs = {(p.first.lower(), p.last.lower()) for p in people if p.first and p.last}


CONTACT = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"\bhttps?://\S+"), "[LINK]"),
    (re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)|\bSSN\b[\s:#]*\d{3}[ -]?\d{2}[ -]?\d{4}(?!\d)"), "[SSN]"),
    (re.compile(r"(?<!\d)(?:\+?1[ .-])?(?:\(\d{3}\) ?|\d{3}[ .-])?\d{3}[ .-]\d{4}(?!\d)"), "[PHONE]"),
    (re.compile(r"\bMRN\b[\s:#]*[0-9OIl]+(?:[ -][0-9OIl]+)*"), "[MRN]"),
    (re.compile(r"\b\d{1,5}\s+[A-Z][a-z]+\s+(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Court)\b\.?"), "[ADDRESS]"),
]
RELATIVE = re.compile(r"\b((?:[Ww]ife|[Hh]usband|[Dd]aughter|[Ss]on|[Mm]other|[Ff]ather|[Ss]ister|[Bb]rother|"
                      r"[Pp]artner),?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b")
TITLE = re.compile(r"\b(Mr|Mrs|Ms|Miss)\b\.?\s+[A-Z][\w'-]+")
OLD_AGE = [
    (re.compile(r"\b(?:9\d|1[01]\d)([ -]year[ -]old|\s*y/?o\b)"), r"90+\1"),
    (re.compile(r"\b([Aa]ged?)\s+(?:9\d|1[01]\d)\b"), r"\1 90+"),
]

ISO = re.compile(r"(?<!\d)(\d{4})[-/](\d{2})[-/](\d{2})(?!\d)")
ISO_PIECES = re.compile(r"((?<!\d)\d{4}[-/]\d{2}[-/]\d{2}(?!\d))")
SLASH = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\d/])")
DASHED = re.compile(r"(?<![\d.-])(\d{1,2})[.-](\d{1,2})[.-](\d{4})(?![\d-])")
MDY = re.compile(rf"\b({MONTH})[\s-]+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+|-)(\d{{4}})\b")
DMY = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s-]+(?:of\s+)?({MONTH})(?:,?\s+|-)(\d{{4}})\b")
DMY_SHORT = re.compile(rf"\b(\d{{1,2}})-({MONTH})-(\d{{2}})\b")
MONTH_YEAR = re.compile(rf"\b(?:{MONTH}[\s-]+|(?<![\d/])(?:0?[1-9]|1[0-2])/)(\d{{4}})\b(?!/)")


def _day(year, month, day) -> date | None:
    if len(str(year)) == 2:
        # A note is never written about the future, so a later year belongs to the last century.
        year = int(year) + (2000 if int(year) <= date.today().year % 100 else 1900)
    year = int(year)
    month = MONTHS[month[:3].lower()] if not str(month).isdigit() else int(month)
    try:
        return date(year, month, int(day))
    except ValueError:
        return None


def _dates(text: str, rule: DateRule) -> str:
    def put(order):
        def swap(m):
            day = _day(*(m[i] for i in order))
            try:
                return rule.text(day) if day else "[DATE]"
            except OverflowError:
                return "[DATE]"
        return swap

    # One output form at a time: a shifted ISO date must not be read and shifted again.
    parts = []
    for i, piece in enumerate(ISO_PIECES.split(text)):
        if i % 2:
            parts.append(ISO.sub(put((1, 2, 3)), piece))
            continue
        for pattern, order in ((SLASH, (3, 1, 2)), (DASHED, (3, 1, 2)), (MDY, (3, 1, 2)), (DMY, (3, 2, 1)),
                               (DMY_SHORT, (3, 2, 1))):
            piece = pattern.sub(put(order), piece)
        parts.append(MONTH_YEAR.sub(r"\1", piece))
    return "".join(parts)


@lru_cache(maxsize=4096)
def _name_pattern(name: str) -> re.Pattern:
    # Short names are often words (Will, May), so those only count when capitalised.
    flags = 0 if len(name) <= 4 else re.IGNORECASE
    return re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", flags)


def redact(text: str, person: Person, roster: Roster, rule: DateRule) -> str:
    for pattern, tag in CONTACT:
        text = pattern.sub(tag, text)
    text = re.sub(r"[A-Za-z0-9-]{4,}", lambda m: "[MRN]" if m[0].lower() in roster.keys else m[0], text)
    if roster.pairs:
        words = list(re.finditer(r"[A-Za-z][\w'-]*", text))
        for a, b in reversed(list(itertools.pairwise(words))):
            pair = (a[0].lower(), b[0].lower())
            if pair in roster.pairs or pair[::-1] in roster.pairs:
                text = text[:a.start()] + "[NAME]" + text[b.end():]
    for name in (person.last, person.first):
        if len(name) >= 2:
            text = _name_pattern(name).sub("[NAME]", text)
    text = TITLE.sub("[NAME]", RELATIVE.sub(r"\1 [NAME]", text))
    if rule.mode != "actual":
        text = _dates(text, rule)
    if rule.mode in ("year", "offset"):
        for pattern, new in OLD_AGE:
            text = pattern.sub(new, text)
    return text


@dataclass(frozen=True)
class Hit:
    start: int
    end: int
    seen: str
    why: str


# Letters and digits a scanner mixes up count as the same sign.
_LOOKALIKE = str.maketrans({"0": "o", "1": "l", "i": "l", "|": "l", "5": "s", "8": "b"})
_DIGITLIKE = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1"})
DATE_LEFT = [SLASH, re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?[\s-]+(?:of\s+)?{MONTH}(?!\w)"),
             re.compile(rf"\b{MONTH}[\s-]+\d{{1,2}}(?:st|nd|rd|th)?\b"),
             re.compile(r"(?<!\d)(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?!\d)"),
             re.compile(r"\b(?:on|since|from|until)\s+\d{1,2}/\d{1,2}\b")]


def one_apart(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def _shade(word: str) -> str:
    return word[0] + "•" * max(len(word) - 2, 1) + word[-1]


def second_look(text: str, person: Person, roster: Roster, mode: str) -> list[Hit]:
    hits = []
    for m in re.finditer(r"[A-Za-z0-9|][\w|'-]*", text):
        token = m[0].lower().translate(_LOOKALIKE)
        for name, kind in ((person.last, "surname"), (person.first, "first name")):
            plain = name.lower().translate(_LOOKALIKE)
            if len(plain) >= 4 and (token == plain or (len(plain) >= 6 and one_apart(token, plain))):
                hits.append(Hit(m.start(), m.end(), _shade(m[0]), f"reads like this patient's {kind}"))
                break
        else:
            if m[0].removesuffix("'s") in roster.surnames:
                hits.append(Hit(m.start(), m.end(), _shade(m[0]), "is the surname of another patient on the list"))
    for m in re.finditer(r"[0-9OoIl][0-9OoIl -]{4,}[0-9OoIl]", text):
        run = re.sub(r"\D", "", m[0].translate(_DIGITLIKE))
        if any(d in run for d in roster.digits):
            hits.append(Hit(m.start(), m.end(), _shade(m[0]), "reads like a patient's record number"))
        elif re.search(r"\d{9}", m[0]):
            hits.append(Hit(m.start(), m.end(), _shade(m[0]), "is a long number: a phone, an account or an ID"))
    if mode != "actual":
        for pattern in DATE_LEFT:
            for m in pattern.finditer(text):
                if not any(h.start < m.end() and m.start() < h.end for h in hits):
                    hits.append(Hit(m.start(), m.end(), _shade(m[0]), "is a date the rule did not convert"))
    return sorted(hits, key=lambda h: h.start)


def mask(text: str, hits: list[Hit]) -> str:
    return _swap(text, hits, lambda _: "[REMOVED]")


def shade(text: str, hits: list[Hit]) -> str:
    """The note as a person may read it while deciding: every doubtful word is blanked."""
    return _swap(text, hits, lambda hit: hit.seen)


def _swap(text, hits, new) -> str:
    for hit in sorted(hits, key=lambda h: h.start, reverse=True):
        text = text[:hit.start] + new(hit) + text[hit.end:]
    return text


ECOG = re.compile(r"\bECOG(?:\s+(?:PS|performance\s+status))?(?:\s+score)?\s*(?:of|is|was|now|today|:|=)?\s*"
                  r"([0-4])(?!\d|\.\d)(?:\s*(?:-|–|to)\s*([0-4])\b)?", re.IGNORECASE)
ECOG_NOW = re.compile(r"\bECOG\b[^.;\n]{0,40}?\b(?:now|currently|today)\s+([0-4])(?=\s*(?:[.,;)]|$))", re.IGNORECASE)


def read_ecog(text: str) -> tuple[bool, int | None]:
    """(is a score written, the score). A range or two different scores leave the score open."""
    now = {int(m[1]) for m in ECOG_NOW.finditer(text)}
    if len(now) == 1:
        return True, now.pop()
    scores = {int(s) for m in ECOG.finditer(text) for s in m.groups() if s}
    return bool(scores), scores.pop() if len(scores) == 1 else None
