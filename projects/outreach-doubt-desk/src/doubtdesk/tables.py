"""Read a visitor's workspace: six small tables as text, checked row by row."""

import csv
import io
import math
import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from .sample import COLUMNS

LABELS = {"messages": "Messages", "crm": "CRM", "billing": "Billing", "product": "Product usage",
          "support": "Support", "people": "People"}
MAX_ROWS = 300
MAX_MESSAGES = 60
MAX_CELL = 200
PLAYS = ("renew", "expand", "intro")
CHOICES = {
    ("messages", "play"): PLAYS,
    ("billing", "status"): ("active", "ended"),
    ("support", "status"): ("open", "closed"),
    ("support", "severity"): ("p1", "p2", "p3", "p4"),
    ("people", "status"): ("ok", "unsubscribed", "bounced", "left"),
}
DATES = {("crm", "deal_activity"), ("billing", "renews"), ("support", "opened"), ("people", "last_email")}
NUMBERS = {("billing", "plan_tb"), ("billing", "overdue_days"), ("product", "used_tb")}
NEEDED = {("messages", "id"), ("messages", "play"), ("messages", "company"), ("messages", "email"), ("crm", "id"),
          ("billing", "id"), ("billing", "status"), ("product", "id"), ("support", "id"), ("support", "severity"),
          ("support", "status"), ("people", "email"), ("people", "name"), ("people", "status")}


class BadInput(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


Short = Annotated[str, StringConstraints(max_length=300)]


class Part(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)


class Feed(Part):
    synced: Short
    limit_hours: float = Field(ge=0.1, le=720)
    pending: str = ""


class Feeds(Part):
    crm: Feed
    billing: Feed
    product: Feed
    support: Feed
    people: Feed


class Tables(Part):
    messages: str
    crm: str
    billing: str
    product: str
    support: str
    people: str


class Rules(Part):
    quiet_days: int = Field(ge=0, le=90)
    full_percent: float = Field(ge=10, le=150)
    renew_days: int = Field(ge=1, le=365)
    deal_days: int = Field(ge=1, le=365)
    claims: list[Short] = Field(max_length=5)


class Answer(Part):
    a: Short
    b: Short
    same: bool


class Sent(Part):
    message: Short
    company: Short
    domain: Short
    email: Short
    play: Literal["renew", "expand", "intro"]
    text: Annotated[str, StringConstraints(max_length=4000)]
    at: Short


class Workspace(Part):
    now: Short
    tables: Tables
    feeds: Feeds
    rules: Rules
    answers: list[Answer] = Field(max_length=300)
    switches: dict[Short, Literal["renew", "expand", "intro"]] = Field(max_length=MAX_MESSAGES)
    sent: list[Sent] = Field(max_length=300)


def moment(text: str, what: str) -> datetime:
    try:
        got = datetime.fromisoformat(text)
    except ValueError:
        raise BadInput([f"{what} must be a date and time like 2027-01-12T08:00"]) from None
    if got.tzinfo or not 2000 <= got.year <= 2100:
        raise BadInput([f"{what} must be a local time between 2000 and 2100, without a time zone"])
    return got


def cell(name: str, column: str, text: str):
    """The typed value of one cell. Raises ValueError with what is wrong."""
    key = (name, column)
    if not text:
        if key in NEEDED:
            raise ValueError("is empty")
        return 0.0 if key in NUMBERS else None if key in DATES else ""
    if len(text) > MAX_CELL:
        raise ValueError(f"is longer than {MAX_CELL} characters")
    if key in CHOICES:
        if text.lower() not in CHOICES[key]:
            raise ValueError("must be one of " + ", ".join(CHOICES[key]))
        return text.lower()
    if key in DATES:
        try:
            got = date.fromisoformat(text)
        except ValueError:
            got = None
        if got is None or not 2000 <= got.year <= 2100:
            raise ValueError("must be a date like 2027-02-20")
        return got
    if key in NUMBERS:
        try:
            number = float(text)
        except ValueError:
            number = math.nan
        if not 0 <= number <= 1e6:
            raise ValueError("must be a number from 0 to 1000000")
        return number
    if key in {("messages", "email"), ("people", "email")}:
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
            raise ValueError("must be an email address")
        return text.lower()
    return " ".join(text.split())


def rows(name: str, text: str) -> list[dict]:
    label, problems, out, seen = LABELS[name], [], [], set()
    try:
        reader = csv.reader(io.StringIO(text.lstrip("\ufeff").strip()))
        lines = [line for line in reader if any(c.strip() for c in line)]
    except csv.Error as e:
        raise BadInput([f"{label}: cannot read the table ({e})"]) from None
    if not lines:
        return []
    header = [h.strip().lower() for h in lines[0]]
    missing = [c for c in COLUMNS[name] if c not in header]
    if missing:
        raise BadInput([f"{label}: the column {c} is missing in the first line" for c in missing])
    limit = MAX_MESSAGES if name == "messages" else MAX_ROWS
    if len(lines) - 1 > limit:
        raise BadInput([f"{label}: {len(lines) - 1} rows, this demo takes {limit}"])
    key = COLUMNS[name][0]
    for n, line in enumerate(lines[1:], 2):
        row = {}
        for c in COLUMNS[name]:
            i = header.index(c)
            try:
                row[c] = cell(name, c, line[i].strip() if i < len(line) else "")
            except ValueError as e:
                problems.append(f"{label}, row {n}: {c} {e}")
        if row.get(key) in seen:
            problems.append(f"{label}, row {n}: {row[key]} is there twice")
        seen.add(row.get(key))
        out.append(row)
    if problems:
        raise BadInput(problems[:12])
    return out


def write(name: str, table: list[dict]) -> str:
    def show(v):
        return "" if v is None else f"{v:g}" if isinstance(v, float) else v.isoformat() if isinstance(v, date) else v

    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS[name], lineterminator="\n")
    w.writeheader()
    w.writerows({c: show(r.get(c)).upper() if c == "severity" else show(r.get(c)) for c in COLUMNS[name]} for r in table)
    return out.getvalue()


def load(ws) -> tuple[Workspace, dict[str, list[dict]]]:
    try:
        good = Workspace.model_validate(ws)
    except ValidationError as e:
        raise BadInput([f"{' '.join(str(p) for p in x['loc']) or 'input'}: {x['msg']}" for x in e.errors()[:8]]) from None
    tables, problems = {}, []
    for name in COLUMNS:
        try:
            tables[name] = rows(name, getattr(good.tables, name))
        except BadInput as e:
            problems += e.problems
    moment(good.now, "The desk time")
    for name, feed in good.feeds:
        moment(feed.synced, f"{LABELS[name]}: last synced")
    for s in good.sent:
        moment(s.at, "The time of a sent message")
    if problems:
        raise BadInput(problems[:20])
    if sum(len(t) for t in tables.values()) > 2 * MAX_ROWS:
        raise BadInput([f"All tables together hold more than {2 * MAX_ROWS} rows"])
    return good, tables
