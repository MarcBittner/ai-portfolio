"""Closed tickets: reading a visitor's file, masking, and the split between looking and checking."""
import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from functools import cached_property

from .model import PERSON, Condition, Map, Step

MAX_ROWS, MAX_COLUMNS, MAX_CELL = 5000, 30, 4000
LOOK, CYCLE = 3, 5  # of every five tickets in date order, three are searched and two are kept back
DEFAULT_MINUTES = 10.0
PERSONAL = {"name", "requester", "customer", "customer_name", "requester_name", "email", "requester_email"}
AFTER_REPLY = re.compile(r"clos|resol|solv|csat|satisf|rating|reopen|agent|first_answer|handle|outcome")


class DataError(ValueError):
    """The file cannot be used. The text is shown to the reader."""


@dataclass
class Ticket:
    id: str
    day: int
    message: str
    did: str
    minutes: float = DEFAULT_MINUTES
    fields: dict[str, str] = field(default_factory=dict)
    name: str = ""

    @cached_property
    def masked(self) -> str:
        return mask(self.message, self.name)[0]

    @cached_property
    def text(self) -> str:
        return " ".join(self.masked.lower().split())


@dataclass
class Dataset:
    tickets: list[Ticket]
    fields: list[str]
    after_reply: list[str]
    skipped: int = 0
    dated: bool = True
    timed: bool = True

    def split(self, positions: list[int]) -> tuple[list[Ticket], list[Ticket]]:
        look = [self.tickets[i] for i in positions if i % CYCLE < LOOK]
        return look, [self.tickets[i] for i in positions if i % CYCLE >= LOOK]


MASKS = [
    ("link", re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)),
    ("email", re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")),
    ("researcher ID", re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b")),
    ("phone", re.compile(r"(?<![\w.])\+?\(?\d(?:[ ()-]{0,2}\d){8,14}(?!\w)")),
]
WORD = r"[^\W\d_][\w'’-]+"
INTRO = re.compile(r"\b(?i:my name is|i am|i'm|this is)\s+((?:(?:Dr|Prof|Mr|Ms|Mrs)\.?\s+)?[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+)+)")
SIGN_OFF = re.compile(rf"(?im)((?:best|regards|thanks|thank you|kind regards|best wishes|cheers),?\s*\n\s*)({WORD}(?: {WORD}){{0,3}})\s*$")


def mask(text: str, name: str = "") -> tuple[str, list[str]]:
    """Replace what identifies the customer. Returns the text and the kinds that were found."""
    found = []
    for kind, pattern in MASKS:
        text, n = pattern.subn(f"[{kind}]", text)
        if n:
            found.append(kind)
    before = text
    for part in sorted({p for p in re.findall(WORD, name) if len(p) > 2}, key=len, reverse=True):
        text = re.sub(rf"(?i)(?<!\w){re.escape(part)}(?!\w)", "[name]", text)
    text = INTRO.sub(lambda m: m[0].replace(m[1], "[name]"), text)
    text = SIGN_OFF.sub(r"\1[name]", text)
    text = re.sub(r"\[name\](?:\s+\[name\])+", "[name]", text)
    if text != before:
        found.append("name")
    return text, found


def slug(header: str) -> str:
    return re.sub(r"\W+", "_", header.strip().lower()).strip("_")


def open_csv(text: str, arrival: list[str] | None = None) -> Dataset:
    """`arrival` names the columns known when a ticket arrives; without it they are guessed from their names."""
    text = text.lstrip("\ufeff").replace("\0", "")
    if not text.strip():
        raise DataError("The file is empty. Paste a header line and one line per closed ticket.")
    first = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=first.count)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as e:
        raise DataError(f"The file could not be read as CSV: {e}.") from e
    rows = [r for r in rows if any(c.strip() for c in r)]
    head = [slug(h) for h in rows[0]]
    for need in ("message", "agent_did"):
        if need not in head:
            raise DataError(f'The column "{need}" is missing. Found: {", ".join(h for h in head if h)[:300] or "nothing"}.')
    twice = [h for h, n in Counter(head).items() if h and n > 1]
    if twice:
        raise DataError(f'The column "{twice[0][:60]}" appears twice.')
    if len(head) > MAX_COLUMNS:
        raise DataError(f"At most {MAX_COLUMNS} columns, this file has {len(head)}.")
    if len(rows) - 1 > MAX_ROWS:
        raise DataError(f"At most {MAX_ROWS} tickets, this file has {len(rows) - 1}.")
    dated, timed = "opened" in head, "minutes" in head
    own = {"id", "opened", "message", "agent_did", "minutes", ""} | PERSONAL
    others = [h for h in head if h not in own]
    known = [h for h in others if (h in arrival if arrival is not None else not AFTER_REPLY.search(h))]
    tickets, skipped = [], 0
    for n, raw in enumerate(rows[1:], 2):
        row = {h: c.strip()[:MAX_CELL] for h, c in zip(head, raw, strict=False)}
        if not row.get("agent_did"):
            skipped += 1
            continue
        tickets.append(Ticket(
            id=row.get("id") or f"row {n}", day=_day(row.get("opened", ""), n) if dated else len(tickets) // 10,
            message=row.get("message", ""), did=row["agent_did"][:120], minutes=_minutes(row.get("minutes", ""), n),
            fields={h: row.get(h, "")[:200] for h in others},
            name=row.get("name") or row.get("requester") or row.get("customer_name") or row.get("requester_name")
            or row.get("customer", "")))
    if not tickets:
        raise DataError("No ticket in the file has an agent's answer in agent_did.")
    tickets.sort(key=lambda t: t.day)
    return Dataset(tickets, known, [h for h in others if h not in known], skipped, dated, timed)


def _day(text: str, row: int) -> int:
    try:
        return date.fromisoformat(text[:10]).toordinal()
    except ValueError:
        raise DataError(f'Row {row}: opened is "{text[:30]}", it needs a date like 2026-11-30.') from None


def _minutes(text: str, row: int) -> float:
    if not text:
        return DEFAULT_MINUTES
    try:
        minutes = float(text)
    except ValueError:
        minutes = -1
    if not 0 <= minutes <= 10000:
        raise DataError(f'Row {row}: minutes is "{text[:30]}", it needs a number from 0 to 10000.')
    return minutes


def starting_map(d: Dataset) -> Map:
    """A bot's own answers if the file has them, else the agents' most usual answer for each ticket type."""
    if "bot_answer" in d.fields:
        names = [n for n, _ in Counter(t.fields["bot_answer"] for t in d.tickets).most_common(12) if n]
        steps = [Step(id=f"s{i}", when=[Condition(field="bot_answer", value=n)], answer=n[:120])
                 for i, n in enumerate(names, 1)]
        return Map(goal="Let the bot's answers go out where the closed tickets back them.", steps=steps)
    usual = lambda ts: Counter(t.did for t in ts).most_common(1)[0][0]
    if "type" in d.fields:
        kinds = [k for k, _ in Counter(t.fields["type"] for t in d.tickets).most_common(12) if k]
        if kinds:
            return Map(goal="Give the usual answer to each ticket type.", steps=[
                Step(id=f"s{i}", when=[Condition(field="type", value=k)],
                     answer=usual([t for t in d.tickets if t.fields["type"] == k]))
                for i, k in enumerate(kinds, 1)])
    return Map(goal="Give the usual answer.", steps=[Step(id="s1", answer=usual(d.tickets))])


def answer_names(d: Dataset) -> list[str]:
    names = {t.did for t in d.tickets} | {t.fields.get("bot_answer", "") for t in d.tickets}
    if len(names) > 60:
        raise DataError(f"agent_did holds {len(names)} different answers. Group them into at most 60 first.")
    return sorted(names - {"", PERSON})
