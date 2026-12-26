"""What happened, why a date breaks, and which single step would save it. Every step offered was solved, not guessed."""
import time
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .model import DAYS, WORKDAYS, Day, Job, Person, Place, Short, Week, Window, desk_hours, on_time, order, serves, window_block
from .plan import WEIGHT, Plan, solve

KIND_WORDS = {"directive": "set by a directive", "audit": "promised to the assessors", "own": "our own date", "none": "no date"}

BUDGET = 10.0  # seconds for trying steps, so that a very large week still answers


class Away(BaseModel):
    type: Literal["away"]
    person: Short
    until: Day


class Failed(BaseModel):
    type: Literal["failed"]
    job: Short
    hours: float = Field(gt=0, le=12)


class Pulled(BaseModel):
    type: Literal["pulled"]
    job: Short
    due: Day


Event = Annotated[Away | Failed | Pulled, Field(discriminator="type")]


class Step(BaseModel):
    type: Literal["clear", "window", "evening", "reserve", "vendor"]
    person: Short | None = None
    skill: Short | None = None
    day: Day | None = None
    system: Short | None = None


class NotPossible(ValueError):
    pass


def _find(items, key, value, what):
    got = next((x for x in items if getattr(x, key) == value), None)
    if got is None:
        raise NotPossible(f"There is no {what} called {value}.")
    return got


def after_events(week: Week, events: list[Event]) -> Week:
    w = week.model_copy(deep=True)
    for e in events:
        if e.type == "away":
            p = _find(w.people, "name", e.person, "person")
            p.away = DAYS[:DAYS.index(e.until) + 1]
        elif e.type == "pulled":
            j = _find(w.jobs, "id", e.job, "job")
            j.kind, j.due = "directive", e.due
        else:
            j = _find(w.jobs, "id", e.job, "job")
            fix = f"{j.id[:34]}-FIX"
            if any(x.id == fix for x in w.jobs):
                raise NotPossible(f"{j.id} is already marked as failed.")
            w.jobs.append(Job(id=fix, name=f"Repair first: {j.name}"[:80], system=j.system, hours=e.hours, skill=j.skill, where="desk",
                              due="later", kind="none"))
            j.after, j.not_before = [*j.after, fix], "Tue"
    return w


def with_step(week: Week, s: Step) -> Week:
    w = week.model_copy(deep=True)
    if s.type == "reserve":
        w.reserve = w.reserve // 2
    elif s.type == "clear":
        p = _find(w.people, "name", s.person, "person")
        p.can = [*p.can, s.skill]
        p.learning = [x for x in p.learning if x != s.skill]
    elif s.type == "evening":
        _find(w.people, "name", s.person, "person").windows += 1
    elif s.type == "window":
        same = next((x for x in w.windows if x.day == s.day), None)
        if same:
            same.systems = [*same.systems, s.system]
        else:
            w.windows.append(Window(day=s.day, hours=4, systems=[s.system]))
    elif s.type == "vendor":
        # model_construct: the name may be longer than one typed into a table
        w.people.append(Person.model_construct(name=f"Vendor {s.skill} {s.day}", can=[s.skill], learning=[], vendor=True, windows=1,
                                               hours=[8 if d == s.day else 0 for d in WORKDAYS], away=[d for d in DAYS if d != s.day]))
    return w


def check_step(week: Week, s: Step) -> None:
    need = {"clear": ("person", "skill"), "window": ("day", "system"), "evening": ("person",), "reserve": (), "vendor": ("skill", "day")}[s.type]
    if any(getattr(s, n) is None for n in need) or (s.type == "vendor" and s.day not in ("Wed", "Thu", "Fri")):
        raise NotPossible("That step is not complete.")
    if s.type == "vendor" and any(p.name == f"Vendor {s.skill} {s.day}" for p in week.people):
        raise NotPossible(f"A vendor for {s.skill} is already booked for {s.day}.")


def words(week: Week, s: Step) -> tuple[str, str]:
    """The step, and what it costs."""
    if s.type == "clear":
        return f"Clear {s.person} for {s.skill} work", f"{s.person} is learning it. You sign that {s.person} is ready: the app cannot judge that."
    if s.type == "window":
        owners = f"The owners of the {s.system} systems must accept downtime on {s.day}."
        if any(w.day == s.day for w in week.windows):
            return f"Open the {s.day} window for {s.system} too", owners
        return f"Ask for an extra {s.day} window for {s.system}", f"Four hours. {owners} They need a day's notice."
    if s.type == "evening":
        return f"Ask {s.person} to work one more window", f"{s.person} agreed to {_find(week.people, 'name', s.person, 'person').windows} this week."
    if s.type == "reserve":
        return f"Hold back {week.reserve // 2}% for incidents, not {week.reserve}%", "Less room for tickets and outages, for the whole team."
    return f"Book a vendor for {s.skill}, {s.day}", "One paid day: eight desk hours and that day's window. Two days' notice, so not before Wednesday."


def steps(week: Week, missed: list[Job]) -> list[Step]:
    """All single steps worth trying for these dates. Cheap ones first; that order breaks ties."""
    chain, todo = {}, [j.id for j in missed]
    index = {j.id: j for j in week.jobs}
    while todo:
        j = index[todo.pop()]
        if j.id not in chain:
            chain[j.id] = j
            todo += j.after
    skills = sorted({j.skill for j in chain.values()})
    systems = sorted({j.system for j in chain.values() if j.where == "window"})
    last = max(DAYS.index(j.due) for j in missed)
    out = [Step(type="clear", person=p.name, skill=s) for p in week.people for s in p.learning if s in skills]
    out += [Step(type="window", day=d, system=s) for s in systems for d in WORKDAYS[1:last + 1]
            if not any(w.day == d and ("any" in w.systems or s in w.systems) for w in week.windows)]
    out += [Step(type="evening", person=p.name) for p in week.people if set(p.can) & set(skills) and len(week.windows) > p.windows]
    out += [Step(type="reserve")] if week.reserve >= 2 else []
    booked = {p.name for p in week.people}
    out += [Step(type="vendor", skill=s, day=d) for s in skills for d in ("Wed", "Thu", "Fri")
            if DAYS.index(d) <= last and f"Vendor {s} {d}" not in booked and len(week.people) < 12]
    return out


def _held(week: Week, now: Plan) -> frozenset[str]:
    return frozenset(j.id for j in week.jobs if j.id not in now.missed)


def try_steps(week: Week, now: Plan, budget: float = BUDGET) -> tuple[list[dict], int]:
    """Solves the week again with each step. Returns the results, the best first, and how many there was no time for."""
    late = [j for j in week.jobs if j.id in now.missed]
    todo = steps(week, late) if late else []
    held = _held(week, now)
    out, end = [], time.monotonic() + budget
    for s in todo:
        if time.monotonic() > end:
            break
        then = solve(with_step(week, s), dates_only=True, keep=held)
        title, price = words(week, s)
        out.append({"step": s.model_dump(exclude_none=True), "title": title, "price": price, "helps": then.cost < now.cost,
                    "cost": then.cost, "proven": then.proven and now.proven, "saves": [i for i in now.missed if i not in then.missed],
                    "loses": [i for i in then.missed if i not in now.missed]})
    return sorted(out, key=lambda x: x["cost"]), len(todo) - len(out)


def why(week: Week, plan: Plan, job: Job) -> list[dict]:
    """For every slot before the date and everybody cleared for the job: the first rule that closes it."""
    index = {j.id: j for j in week.jobs}
    held: dict[tuple[str, str], list[Job]] = {}
    for i, at in plan.places.items():
        held.setdefault((at.person, at.block), []).append(index[i])
    if job.where == "desk":
        slots = [(d, None) for d in WORKDAYS]
    else:
        slots = [(window_block(w.day), w) for w in sorted(week.windows, key=lambda w: DAYS.index(w.day)) if serves(w, job)]
    slots = [(b, w) for b, w in slots if DAYS.index(b[:3]) <= DAYS.index(job.due)]
    people = [p for p in week.people if job.skill in p.can]
    if not people:
        return [{"slot": "", "person": "", "text": f"Nobody in the team is cleared for {job.skill}."}]
    if not slots:
        return [{"slot": "", "person": "", "text": f"No window for {job.system} opens before {job.due} ends."}]
    out = []
    for b, w in slots:
        for p in people:
            out.append({"slot": b, "person": p.name, "text": _closed(week, plan, job, p, b, w, held)})
    return out


def _closed(week, plan, job, p, b, w, held) -> str:
    waits = [a for a in job.after if a not in plan.places or order(plan.places[a].block) >= order(b)]
    if b[:3] in p.away:
        return "away"
    if order(b) < order(job.not_before):
        return f"{job.id} failed on Monday and cannot be repeated before {job.not_before}"
    if waits:
        a = plan.places.get(waits[0])
        return f"{waits[0]} must be done first, and it {'is planned for ' + a.block if a else 'has no slot this week'}"
    room = w.hours if w else desk_hours(week, p, b)
    mine = held.get((p.name, b), [])
    if job.hours > room + 1e-9:
        return f"the job needs {job.hours:g} h, and there are {room:g} h"
    if job.hours > room - sum(j.hours for j in mine) + 1e-9:
        return f"taken by {', '.join(j.id for j in mine)} ({sum(j.hours for j in mine):g} of {room:g} h)"
    twins = {*job.apart, *(j.id for j in week.jobs if job.id in j.apart)}
    twin = next((a for a in sorted(twins) if a in plan.places and plan.places[a].block == b), None)
    if twin:
        return f"{twin} is in this window, and the two halves must not be down together"
    nights = {bb for (who, bb) in held if who == p.name and bb.endswith("window")}
    if w and b not in nights and len(nights) >= p.windows:
        return f"already works {len(nights)} windows, as agreed" if p.windows else "agreed to no window this week"
    return "free, but the search ran out of time before it found this"


def ask_by(job: Job, notice: int) -> tuple[str, bool]:
    """The last day to ask for more time, and whether that day is already behind us (today is Monday)."""
    i = DAYS.index(job.due) - notice
    return DAYS[max(i, 0)], i < 0


def request_text(week: Week, plan: Plan, job: Job, notice: int) -> str:
    at: Place | None = plan.places.get(job.id)
    day, late = ask_by(job, notice)
    reasons = why(week, plan, job)
    lines = [f"Request for more time: {job.name}", "", f"System: {job.system}",
             f"Date at risk: {job.due} this week, {KIND_WORDS[job.kind]}.",
             f"New date: {at.block.replace(' window', ', in the maintenance window')} ({at.person})." if at
             else "New date: [to be agreed, there is no slot this week].", "", "Why the date cannot be kept:"]
    lines += [f"- {' '.join(x for x in (r['slot'], r['person']) if x)}: {r['text']}" if r["slot"] else f"- {r['text']}" for r in reasons]
    lines += ["", "What protects the system until then: [fill in before sending]",
              f"This request is {'already late. Call first, then send it.' if late else f'due by {day}.'}"]
    return "\n".join(lines)


def answer(week: Week, events: list[Event], taken: list[Step], reserve: int | None, notice: int) -> dict:
    base = solve(week)
    now_week = after_events(week, events)
    if reserve is not None:
        now_week.reserve = reserve
    keep = _held(week, base)
    for s in taken:
        check_step(now_week, s)
        keep = _held(now_week, solve(now_week, dates_only=True, keep=keep))  # the same tie-break as when the step was offered
        now_week = with_step(now_week, s)
    now = solve(now_week, base.places, keep=keep)
    index = {j.id: j for j in now_week.jobs}
    tried, untried = try_steps(now_week, now)
    dated = [j for j in now_week.jobs if j.due != "later" and WEIGHT[j.kind]]
    return {
        "week": now_week.model_dump(),
        "before": {i: p.model_dump() for i, p in base.places.items()}, "before_missed": base.missed,
        "places": {i: p.model_dump() for i, p in now.places.items()},
        "moved": now.moved, "proven": now.proven and base.proven, "dated": len(dated),
        "kept": sum(on_time(j, now.places.get(j.id)) for j in dated),
        "missed": [{"id": i, "why": why(now_week, now, index[i]), "ask_by": ask_by(index[i], notice)[0], "too_late": ask_by(index[i], notice)[1],
                    "request": request_text(now_week, now, index[i], notice)} for i in now.missed if index[i].kind != "none"],
        "tried": tried, "untried": untried,
        "room": {p.name: {d: desk_hours(now_week, p, d) for d in WORKDAYS} for p in now_week.people},
    }
