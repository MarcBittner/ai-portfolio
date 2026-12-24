"""What the director takes along: a note for the Monday meeting, and the plan as a table."""
import csv
import io

from .choose import Plan
from .explain import day, hours
from .tables import Book

STATUS = {"on time": "On time", "agreed": "New date agreed", "moved": "Moves", "late": "Late", "nobody": "No room",
          "stopped": "Stopped"}


def note(book: Book, plan: Plan, headline: str, alone: str, short: dict | None, calls: list[dict],
         carried: list[dict]) -> str:
    items, out = {i.id: i for i in book.work}, [f"Security work, four weeks from {day(book.calendar.starts_on)}", "",
                                               headline, alone]
    if short:
        out += ["", f"Where it is short: {short['text']} That is {hours(short['short'])} too few."]
    if calls:
        out += ["", "To settle"]
        out += [f"- {c['college']}, {c['contact']}, by {day(c['by'])}: {c['title']}. {c['text']}" for c in calls]
    hands = [r for r in plan.rows if r.person and items[r.id].owner != r.person]
    if hands:
        out += ["", "Work that changes hands"]
        for r in hands:
            i = items[r.id]
            extra = [f"{hours(r.handover)} of handover"] * (r.handover > 0) + ["needs an account there"] * r.needs_access
            out.append(f"- {i.college}, {i.work}: {i.owner or 'no owner'} to {r.person}"
                       + (f" ({', '.join(extra)})" if extra else ""))
    stopped = [items[r.id] for r in plan.rows if r.status == "stopped"]
    if stopped:
        out += ["", "Stopped", *(f"- {i.college}, {i.work}" for i in stopped)]
    if carried:
        out += ["", "Work nobody pays for", *(f"- {c['college']}: {hours(c['hours'])}, ${c['cost']:,.0f}" for c in carried)]
    if plan.spend:
        out += ["", f"Outside help: ${plan.spend:,.0f}"]
    out += ["", "Hours planned, of hours there are, week by week"]
    out += [f"- {name}: " + ", ".join(f"{round(w, 1):g} of {round(r, 1):g}"
                                      for w, r in zip(plan.weeks[name], plan.room[name], strict=True))
            for name in plan.weeks if sum(plan.weeks[name])]
    return "\n".join(out) + "\n"


def _cell(value) -> str:
    text = str(value if value is not None else "")
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def as_csv(book: Book, plan: Plan) -> str:
    out = io.StringIO()
    write = csv.writer(out, lineterminator="\n")
    write.writerow(["id", "college", "work", "hours", "due", "status", "new date", "finished", "who", "handover hours"])
    for i, r in zip(book.work, plan.rows, strict=True):
        new = i.move_to if r.status in ("moved", "agreed") else None
        write.writerow([_cell(c) for c in (i.id, i.college, i.work, f"{i.hours:g}", i.due, STATUS[r.status], new,
                                           r.finish, r.person, f"{r.handover:g}" if r.handover else "")])
    return out.getvalue()
