"""Run a proposed alert change against pages that really happened."""

from datetime import date, datetime, timedelta

from .model import BUDGET_MIN, SEVERITIES, Change, Page, Person, Result

HOLDS = (0, 5, 10, 15, 30)
GROUPS = (0, 30, 60, 240)
TRIED = len(HOLDS) * len(GROUPS) * 2 - 1  # with and without a ticket, less "leave as it is"


def local(when: datetime, person: Person | None) -> datetime:
    return when + timedelta(hours=person.utc_offset if person else 0)


def is_night(when: datetime, person: Person | None) -> bool:
    hour = local(when, person).hour
    return hour >= 22 or hour < 7


def night_of(when: datetime, person: Person | None) -> date:
    """23:00 and 02:00 the next morning are the same night."""
    return (local(when, person) - timedelta(hours=12)).date()


def replay_rule(pages: list[Page], change: Change, people: dict[str, Person]) -> Result:
    out = Result(pages_before=len(pages))
    head: tuple[Page, datetime] | None = None
    for page in sorted(pages, key=lambda p: (p.fired_at, p.id)):
        person = people.get(page.paged)
        out.night_before += is_night(page.fired_at, person)
        if change.mute:
            out.fate[page.id] = "never paged: muted"
            if page.real:
                out.lost.append(page.id)
            continue
        if change.hold and page.open_min <= change.hold:
            out.fate[page.id] = f"never paged: cleared within {change.hold} min"
            if page.real:
                out.lost.append(page.id)
            continue
        send = page.fired_at + timedelta(minutes=change.hold)
        if change.group and head and send - head[1] <= timedelta(minutes=change.group):
            first = head[0]
            out.fate[page.id] = f"joined page {first.id}"
            escalates = SEVERITIES.index(page.severity) < SEVERITIES.index(first.severity)
            over = first.fired_at + timedelta(minutes=first.open_min) < page.fired_at
            if page.real and (not first.real or escalates or over):
                out.hidden.append(page.id)
            continue
        if change.ticket:
            out.tickets += 1
            out.fate[page.id] = "ticket for the next business morning"
            if page.real and page.severity != "sev3":
                out.late.append(page.id)
            continue
        head = (page, send)
        out.delivered.append((page, send))
        out.night_after += is_night(send, person)
        out.fate[page.id] = f"paged {change.hold} min later" if change.hold else "pages as before"
        if change.hold and page.real:
            out.delays[page.id] = change.hold
            if change.hold > BUDGET_MIN[page.severity]:
                out.late.append(page.id)
    out.pages_after = len(out.delivered)
    return out


def needs_signoff(pages: list[Page], change: Change) -> bool:
    return not change.empty and any(p.kind == "security" and p.boundary == "fedramp" for p in pages)


def recommend(pages: list[Page], people: dict[str, Person]) -> tuple[Change | None, Result]:
    """The safe change that removes the most night pages, then the most pages, then does the least."""
    unchanged = replay_rule(pages, Change(), people)
    best: tuple[tuple, Change, Result] | None = None
    for ticket in (False, True):
        for group in GROUPS:
            for hold in HOLDS:
                change = Change(hold, group, ticket)
                result = replay_rule(pages, change, people)
                if change.empty or not result.safe or result.pages_after >= unchanged.pages_after:
                    continue
                score = (result.night_after, result.pages_after, ticket, bool(group) + bool(hold), group, hold)
                if best is None or score < best[0]:
                    best = (score, change, result)
    return (best[1], best[2]) if best else (None, unchanged)
