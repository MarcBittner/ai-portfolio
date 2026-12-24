"""Says in words why the week does not fit, why a date can or cannot move, and whom to call about what."""
from datetime import date

import networkx as nx

from .choose import Choices, Plan, able, settle
from .days import DAYS, timetable
from .tables import FIXED, Book, College, Item


def day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def hours(h: float) -> str:
    return f"{round(h, 1):g} h"


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def shortage(book: Book, choices: Choices) -> dict | None:
    """The tightest group: work that must be done by its date, and everyone who can do it by then.

    A maximum flow from work to the days of people finds it. Handovers are ignored, so the real gap is never smaller.
    """
    cal, graph, cents = book.calendar, nx.DiGraph(), 100
    items, helped = {i.id: i for i, _ in settle(book, choices)}, False
    for item in items.values():
        people = able(book, item, choices)
        if not people:
            continue
        helped = helped or any(p.outside for p in people)
        graph.add_edge("from", item.id, capacity=round(item.hours * cents))
        for p in people:
            for d in range(book.start_for(item, p), cal.end(item.due)):
                graph.add_edge(item.id, (p.name, d))
                room = (p.week_hours[d // 5] + (0 if p.outside else choices.extra_hours)) / 5
                graph.add_edge((p.name, d), "to", capacity=round(room * cents))
    if "to" not in graph:
        return None
    needed = sum(graph["from"][n]["capacity"] for n in graph["from"])
    fits, (inside, _) = nx.minimum_cut(graph, "from", "to")
    if needed <= fits:
        return None
    # Groups that share no person are separate shortages. Show the worst.
    groups = []
    for part in nx.connected_components(graph.subgraph(inside - {"from"}).to_undirected()):
        work = [i for i in items if i in part]
        slots = [n for n in part if isinstance(n, tuple)]
        room = sum(graph[n]["to"]["capacity"] for n in slots) / cents
        need = sum(items[i].hours for i in work)
        if work and need > room:
            people = [p.name for p in book.people if any(s[0] == p.name for s in slots)]
            groups.append({"short": round(need - room, 1), "need": need, "room": round(room, 1), "people": people,
                           "work": work, "by": max(items[i].due for i in work)})
    worst = max(groups, key=lambda g: g["short"])
    skills = sorted({items[i].needs for i in worst["work"]})
    what = f"{listed(skills).capitalize()} work due by {day(worst['by'])} needs {hours(worst['need'])}."
    only = "Only" if helped or not any(p.outside for p in book.people) else "On the team, only"
    who = f"{only} {listed(worst['people'])} can do it" if worst["people"] else "Nobody can do it in time"
    have = f", and they have {hours(worst['room'])} in time" if len(worst["people"]) > 1 else \
        f", with {hours(worst['room'])} in time" if worst["people"] else ""
    return {**worst, "total": round((needed - fits) / cents, 1), "text": f"{what} {who}{have}."}


def unmanaged(book: Book, choices: Choices) -> dict:
    """What happens if nobody decides: owners keep their work and do it in order of date."""
    cal = book.calendar
    jobs = {p.name: [] for p in book.people if not p.outside}
    items = [i for i, _ in settle(book, choices)]
    late, handover = [], 0.0
    for item in items:
        team = [p for p in book.people if p.name in jobs and item.needs in p.skills and p.name not in item.not_by]
        team.sort(key=lambda p: (p.name != item.owner, not book.knows(item, p)))
        if team:
            p = team[0]
            handover += book.handover(item, p)
            jobs[p.name].append((item.id, book.hours_for(item, p), book.start_for(item, p), item.due))
        else:
            late.append(item.id)
    people = {}
    for p in book.people:
        if p.name not in jobs:
            continue
        mine = jobs[p.name]
        done = timetable(cal, p.week_hours, mine).finish
        late += [j[0] for j in mine if done.get(j[0], DAYS) >= cal.end(j[3])]
        short, by = 0.0, None
        for end in sorted({j[3] for j in mine}):
            room = sum(p.week_hours[d // 5] / 5 for d in range(cal.end(end)))
            gap = sum(j[1] for j in mine if j[3] <= end) - room
            if gap > short + 0.05:
                short, by = gap, end
        people[p.name] = {"short": round(short, 1), "by": by, "work": [j[0] for j in mine]}
    order = [i.id for i in items if i.id in late]
    return {"missed": order, "fixed": sum(i.set_by in FIXED for i in items if i.id in late), "people": people,
            "handover": handover}


def can_move(book: Book, item: Item, answer: str | None = None) -> str:
    if answer == "keep":
        return "No: you said this date stays"
    if answer == "agreed":
        return "Moved already"
    if answer == "ask":
        return f"Yes, to {day(item.move_to)} as a favour"
    if item.set_by == "incident":
        return "No: an open incident goes first"
    if item.set_by == "law":
        return "No: set by law, an insurer or an auditor"
    if item.move_to is None:
        return "No: no later date allowed"
    if item.set_by == "us":
        return f"Yes, to {day(item.move_to)}: our own date"
    if not item.can_move(book):
        return f"No: notice was due by {day(item.notice_by(book))}"
    return f"Yes, to {day(item.move_to)} if told by {day(item.notice_by(book))}"


def money(book: Book, plan: Plan, college: College) -> dict | None:
    """Work beyond the hours or the services a college has bought, and the day the bought hours run out."""
    placed = {r.id: r for r in plan.rows if r.person}
    mine = [i for i in book.work if i.college == college.name and i.id in placed and i.set_by != "us"]
    covered = [i for i in mine if i.needs in college.covers]
    outside = [i for i in mine if i.needs not in college.covers]
    over = max(0.0, sum(i.hours for i in covered) - college.hours_left)
    ask = over + sum(i.hours for i in outside)
    if ask < 0.05:
        return None
    runs_out, used = None, 0.0
    for d in range(DAYS):
        for i in covered:
            used += plan.daily.get((i.id, d), 0.0) * i.hours / (i.hours + placed[i.id].handover)
        if over and used > college.hours_left + 0.01:
            runs_out = book.calendar.day(d)
            break
    return {"hours": round(ask, 1), "over": round(over, 1), "cost": round(ask * college.rate, 2),
            "runs_out": runs_out, "services": sorted({i.needs for i in outside}), "work": [i.id for i in outside]}


def refused(book: Book, plan: Plan, choices: Choices, item: Item) -> bool:
    """Whether this work is left out because its college will not pay for more than it has bought."""
    college = book.colleges[item.college]
    if choices.funding.get(college.name) != "no" or item.set_by != "contract":
        return False
    placed = {r.id for r in plan.rows if r.person}
    used = sum(i.hours for i in book.work if i.college == college.name and i.id in placed and i.set_by != "us")
    return item.needs not in college.covers or used + item.hours > college.hours_left


def calls(book: Book, plan: Plan, choices: Choices) -> list[dict]:
    """What the director has to settle with someone else before the plan holds, most urgent first."""
    items, out = {i.id: i for i in book.work}, []
    for r in plan.rows:
        item = items[r.id]
        college = book.colleges[item.college]
        head = {"id": r.id, "college": item.college, "contact": college.contact, "work": item.work}
        if r.status == "moved" and item.set_by == "contract":
            days = book.calendar.between(item.due, item.move_to)
            tell = max(item.notice_by(book), book.calendar.starts_on)
            asked = choices.dates.get(r.id) == "ask"
            out.append({**head, "kind": "move", "by": tell,
                        "title": f"Move “{item.work}” from {day(item.due)} to {day(item.move_to)}",
                        "text": ("The notice period has passed, so this is a favour. " if asked else
                                 f"The contract allows it if they hear by {day(tell)}. ")
                                + f"That is {days} working days later.",
                        "message": f"To the {college.contact}, {item.college}\n\nWe planned to finish "
                                   f"“{item.work}” by {day(item.due)}. We cannot staff it properly before then, and "
                                   f"we ask to move it to {day(item.move_to)}. Please tell us by {day(tell)} if the "
                                   "new date does not work for you."})
        elif r.status in ("late", "nobody") and item.set_by != "us":
            late = book.calendar.between(item.due, r.finish) if r.finish else 0
            unpaid = r.status == "nobody" and refused(book, plan, choices, item)
            when = f"The plan finishes it on {day(r.finish)}, {late} working day{'s' * (late != 1)} late." if late else \
                "They refused more hours, so it is not planned." if unpaid else \
                "The plan has no room for it in these four weeks."
            out.append({**head, "kind": "miss", "by": book.calendar.starts_on,
                        "title": f"“{item.work}” will miss {day(item.due)}",
                        "text": when,
                        "message": f"To the {college.contact}, {item.college}\n\n“{item.work}” is due on "
                                   f"{day(item.due)} and we will not meet that date. "
                                   + (f"Our plan finishes it on {day(r.finish)}. " if r.finish else
                                      "The work goes beyond the hours in your contract, so it is not planned. "
                                      if unpaid else "We do not have a date yet. ")
                                   + "We would like to talk today about what you need in the meantime."})
    for college in book.colleges.values():
        gap = money(book, plan, college)
        if gap and choices.funding.get(college.name) is None:
            first = min((d for (id, d) in plan.daily if id in gap["work"]), default=None)
            by = min([d for d in (gap["runs_out"], book.calendar.day(first) if first is not None else None) if d])
            parts = []
            if gap["over"]:
                parts.append(f"The plan needs {hours(gap['over'])} more than the {hours(college.hours_left)} they have "
                             f"left, which run out on {day(gap['runs_out'])}.")
            if gap["services"]:
                parts.append(f"Their contract does not cover {listed(gap['services'])}.")
            cost = f"${gap['cost']:,.0f}"
            out.append({"id": f"money:{college.name}", "college": college.name, "contact": college.contact,
                        "work": "", "kind": "money", "by": by,
                        "title": f"Get {hours(gap['hours'])} more approved, {cost}", "text": " ".join(parts),
                        "message": f"To the {college.contact}, {college.name}\n\nThe work planned for you in the next "
                                   f"four weeks goes {hours(gap['hours'])} beyond your contract. At ${college.rate:g} "
                                   f"an hour that is {cost}. Please approve this by {day(by)}, or tell us which work "
                                   "should wait."})
    return sorted(out, key=lambda c: (c["kind"] != "miss", c["by"]))
