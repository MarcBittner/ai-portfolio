"""Turns a rough note into work items by rule. Every item keeps the line it came from; lines that are not work are listed, not dropped."""

import calendar
import re
from datetime import date, timedelta

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {m[:3].lower(): i for i, m in enumerate(calendar.month_name) if m}
ACTIONS = (
    "add answer ask assemble book build call chase check clean close collect confirm create decide draft email file finalize find "
    "fix follow get hire order organize plan prepare rebuild renew review schedule send set ship sign summarize turn update write"
).split()  # noqa: SIM905
AREAS = [
    ("Recruiting and onboarding", r"hire|onboard|interview|candidate|analysts? start|laptop|accounts ready"),
    ("Documents and decks", r"deck|slide|document|memo|one[- ]pager|summar"),
    ("Dashboards and systems", r"dashboard|export|form|tracker|system|automat|report"),
    ("Office and events", r"room|offsite|event|office|lunch|travel"),
    ("Partners and clients", r"client|partner|pilot|vendor|clinic|agreement|contract"),
]
YOU = "You"


def split_lines(note: str) -> list[str]:
    parts = []
    for raw in note.splitlines():
        for piece in re.split(r"(?<=[.!?;])\s+", raw.strip()):
            piece = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", piece).strip()
            if piece:
                parts.append(piece)
    return parts


def _next_weekday(start: date, day: int) -> date:
    return start + timedelta(days=(day - start.weekday()) % 7)


def read_due(line: str, start: date) -> tuple[date | None, str]:
    low = line.lower()
    month = r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?"
    month += r"|nov(?:ember)?|dec(?:ember)?)\.? (\d{1,2})\b"
    if m := re.search(month, low):
        mon, day = MONTHS[m[1][:3]], int(m[2])
        for year in (start.year, start.year + 1):
            try:
                found = date(year, mon, day)
            except ValueError:
                return None, ""
            if found >= start:
                return found, m[0]
    if re.search(r"\btoday\b", low):
        return start, "today"
    if re.search(r"\btomorrow\b", low):
        return start + timedelta(1), "tomorrow"
    if m := re.search(r"\b(next )?(" + "|".join(WEEKDAYS) + r")\b", low):
        found = _next_weekday(start, WEEKDAYS.index(m[2]))
        if m[1]:
            found = start + timedelta(days=7 - start.weekday() + WEEKDAYS.index(m[2]))
        return found, m[0]
    if m := re.search(r"\b(end of (?:the )?week|eow|this week)\b", low):
        return _next_weekday(start, 4), m[0]
    if re.search(r"\bnext week\b", low):
        return start + timedelta(days=7 - start.weekday() + 4), "next week"
    if m := re.search(r"\b(end of (?:the )?month|eom)\b", low):
        return date(start.year, start.month, calendar.monthrange(start.year, start.month)[1]), m[0]
    return None, ""


def read_people(line: str, team: list[str]) -> tuple[str, str]:
    """(owner, waiting_on)"""
    waiting = ""
    rest = line
    if m := re.search(r"(?:waiting on|waiting for|blocked by|needs? input from) (\w+)", line, re.IGNORECASE):
        waiting = next((p for p in team if p.lower() == m[1].lower()), m[1])
        rest = line[: m.start()] + line[m.end():]
    named = [(hit.start(), p) for p in team if (hit := re.search(rf"\b{re.escape(p)}\b", rest, re.IGNORECASE))]
    mine = re.search(r"\b(I will|I'll|I need to|I am going to|I have to)\b", rest, re.IGNORECASE)
    if mine and (not named or mine.start() < min(named)[0]):
        return YOU, waiting
    return (min(named)[1] if named else ""), waiting


def is_work(line: str, owner: str, due: date | None) -> bool:
    words = re.findall(r"[a-z]+", line.lower())
    asked = re.search(r"\b(need|needs|should|must|please|to|will)\s+(" + "|".join(ACTIONS) + r")\b", line, re.IGNORECASE)
    bare = bool(words) and words[0] in ACTIONS
    labelled = bool(owner) and bool(re.match(rf"\s*{re.escape(owner)}\s*[:,]", line, re.IGNORECASE))
    return bool(asked or bare or labelled or (owner and due))


def area_of(line: str) -> str:
    return next((name for name, pattern in AREAS if re.search(pattern, line, re.IGNORECASE)), "Operations")


def read_note(note: str, start: date, team: list[str]) -> tuple[list[dict], list[str]]:
    items, other = [], []
    for line in split_lines(note):
        owner, waiting = read_people(line, team)
        due, due_words = read_due(line, start)
        if not is_work(line, owner, due):
            other.append(line)
            continue
        items.append(
            {
                "id": f"T{len(items) + 1}",
                "source": line,
                "title": title_of(line, owner),
                "owner": owner,
                "waiting_on": waiting,
                "due": due.isoformat() if due else "",
                "due_words": due_words,
                "area": area_of(line),
            }
        )
    return items, other


def title_of(line: str, owner: str) -> str:
    text = line.rstrip(".!;")
    if owner and owner != YOU:
        text = re.sub(rf"^{re.escape(owner)}\s*(?::|,| to | needs to | should | will )\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^(somebody|someone) (should|needs to|has to) ", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^I (will|need to|have to|am going to) |^I'll ", "", text, flags=re.IGNORECASE)
    text = re.sub(r",? (waiting on|waiting for|blocked by) .*$", "", text, flags=re.IGNORECASE)
    return text[:1].upper() + text[1:]
