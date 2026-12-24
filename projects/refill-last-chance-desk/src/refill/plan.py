"""Who to call on which day, and what the usual list would have done with the same calls."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from .load import Course
from .pdc import GOAL, Outlook

HORIZON = 120
WATCH = 30  # days ahead: a later deadline needs no call yet, most members refill on their own


@dataclass
class Row:
    course: Course
    look: Outlook


def call_days(today: date):
    d = today
    while (d - today).days <= HORIZON:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def run(queue: list[str], per_day: int, lead: int, today: date, opens: dict[str, list[Row]], skip_late: bool) -> dict:
    """Work through a list. A call helps when the refill, `lead` days later, is not after the last safe day."""
    queue, when, saved, wasted = list(queue), {}, [], 0
    for d in call_days(today):
        if not queue:
            break
        done = 0
        while queue and done < per_day:
            m = queue.pop(0)
            good = [r for r in opens.get(m, []) if r.look.last_refill >= d + timedelta(days=lead)]
            if not good and skip_late:
                continue
            when[m] = d
            done += 1
            saved += good
            wasted += not good
    return {"when": when, "saved": saved, "wasted": wasted, "calls": len(when)}


def plan(rows: list[Row], per_day: int, lead: int, today: date) -> dict:
    opens: dict[str, list[Row]] = defaultdict(list)
    lowest: dict[str, float] = {}
    for r in rows:
        if r.look.status == "open":
            opens[r.course.member].append(r)
        if r.look.status != "out" and r.look.pdc < GOAL:
            lowest[r.course.member] = min(r.look.pdc, lowest.get(r.course.member, 101))
    deadline = {m: min(r.look.last_refill for r in rs) for m, rs in opens.items()}
    edge = today + timedelta(days=WATCH)
    near = {m: [r for r in rs if r.look.last_refill <= edge] for m, rs in opens.items()}
    # The day that decides a member's place is the first one a call can still meet.
    earliest = next(call_days(today)) + timedelta(days=lead)
    place = {m: min(days) for m, rs in near.items() if (days := [r.look.last_refill for r in rs if r.look.last_refill >= earliest])}
    ours = run(sorted(place, key=lambda m: (place[m], -len(near[m]), m)), per_day, lead, today, near, True)
    usual = run(sorted(lowest, key=lambda m: (lowest[m], m)), per_day, lead, today, opens, False)
    return {"ours": ours, "usual": usual, "opens": opens, "deadline": deadline, "soon": {m for m, rs in near.items() if rs}}
