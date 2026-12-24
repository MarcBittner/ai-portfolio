"""Can we promise this? The new work has to be on time, and no promise already made may get worse for it."""
import time
from dataclasses import replace
from datetime import date

from pydantic import BaseModel, Field

from .choose import RANKS, Choices, choose
from .days import WEEKS, Calendar
from .errors import InputError
from .explain import day, hours
from .tables import Book, Item

SECONDS = 20.0  # for one question, however many dates it has to try
HARM = RANKS[:RANKS.index("moved") + 1]


class Request(BaseModel):
    college: str = Field(max_length=160)
    work: str = Field(min_length=1, max_length=160)
    needs: str = Field(min_length=1, max_length=80)
    hours: float = Field(ge=0.25, le=600)
    by: date


def contract_gap(book: Book, choices: Choices, item: Item) -> str:
    college = book.colleges[item.college]
    if item.needs not in college.covers:
        return (f"Sign first: the contract with {college.name} does not cover {item.needs}. "
                f"{hours(item.hours)} at ${college.rate:g} is ${item.hours * college.rate:,.0f}.")
    planned = sum(i.hours for i in book.work if i.college == college.name and i.needs in college.covers
                  and i.set_by != "us" and choices.dates.get(i.id) != "stop")
    over = min(item.hours, planned + item.hours - college.hours_left)
    if over < 0.05:
        return ""
    return (f"Sign first: {college.name} has {hours(college.hours_left)} left and {hours(planned)} are planned. "
            f"This needs {hours(over)} more, ${over * college.rate:,.0f}.")


def answer(book: Book, choices: Choices, request: Request) -> dict:
    if request.college not in book.colleges:
        raise InputError(f"'{request.college}' is not in the colleges table.")
    cal = book.calendar
    if not cal.starts_on <= request.by or (request.by - cal.starts_on).days >= WEEKS * 7:
        raise InputError(f"The date must be from {day(cal.starts_on)} to {day(cal.last)}.")
    taken = {i.id for i in book.work}
    name = next(f"NEW-{n}" for n in range(1, len(taken) + 2) if f"NEW-{n}" not in taken)
    item = Item(name, request.college, request.work, " ".join(request.needs.lower().split()), request.hours,
                Calendar.back(request.by, 0), "contract", None, 2, "", frozenset(), None)
    # The new work is judged on hours and dates here. Who pays for it is the contract line's business.
    free = choices.model_copy(update={"funding": {k: v for k, v in choices.funding.items() if k != item.college}})
    out = {"id": name, "contract": contract_gap(book, choices, item), "pushes": [], "person": "", "date": None}
    if not any(item.needs in p.skills for p in book.people if not p.outside or choices.budget > 0):
        return {**out, "verdict": "nobody", "title": f"No. Nobody on the team can do {item.needs}."}

    began = time.monotonic()
    before = choose(book, free, ranks=HARM, stop=began + SECONDS / 3)
    held = dict(zip(HARM, before.score, strict=True))
    fridays = [cal.day(n * 5 - 1) for n in range(1, WEEKS + 1)]
    for by in [item.due, *(f for f in fridays if f > item.due)]:
        grown = replace(book, work=[*book.work, replace(item, due=by)])
        plan = choose(grown, free, must=name, ranks=("lost hours",), hold=held, stop=began + SECONDS)
        if plan is None:
            continue
        out |= {"person": next(r.person for r in plan.rows if r.id == name), "date": by.isoformat()}
        if by == item.due:
            return {**out, "verdict": "yes", "title": f"Yes, {day(by)} holds."}
        return {**out, "verdict": "later", "title": f"Not by {day(item.due)}. Yes by {day(by)}.",
                "pushes": pushed(book, free, item, before, began + SECONDS)}
    return {**out, "verdict": "no", "title": f"No. It fits nowhere up to {day(cal.last)} without costing another promise.",
            "pushes": pushed(book, free, item, before, began + SECONDS)}


def pushed(book: Book, choices: Choices, item: Item, before, stop: float) -> list[dict]:
    """What saying yes to the wanted date would do to promises already made."""
    plan = choose(replace(book, work=[*book.work, item]), choices, must=item.id, ranks=HARM, stop=stop)
    if plan is None:
        return []
    was, items = {r.id: r for r in before.rows}, {i.id: i for i in book.work}
    out = []
    for r in plan.rows:
        if r.id == item.id or r.status not in ("moved", "late", "nobody"):
            continue
        old, i = was[r.id], items[r.id]
        if i.set_by != "us" and (old.status != r.status or (r.status == "late" and r.finish > old.finish)):
            end = {"moved": f"moves to {day(r.by)}", "nobody": "is not done in these four weeks"}.get(
                r.status) or f"is finished late, on {day(r.finish)}"
            out.append({"id": r.id, "text": f"{i.college}: “{i.work}”, due {day(i.due)}, {end}"})
    return out
