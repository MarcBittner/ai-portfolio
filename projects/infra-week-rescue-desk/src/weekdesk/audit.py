"""Checks a finished plan against each rule, in code that shares nothing with the search."""
from .model import WORKDAYS, Person, Place, Week

ORDER = [f"{d}{w}" for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat") for w in ("", " window")]


def _desk(week: Week, person: Person, day: str) -> float:
    hours = person.hours[WORKDAYS.index(day)]
    return hours if person.vendor else hours * (1 - week.reserve / 100)


def broken_rules(week: Week, places: dict[str, Place]) -> list[str]:
    jobs = {j.id: j for j in week.jobs}
    people = {p.name: p for p in week.people}
    windows = {f"{w.day} window": w for w in week.windows}
    used: dict[tuple[str, str], float] = {}
    out = []
    for i, at in places.items():
        j, p, day = jobs[i], people[at.person], at.block[:3]
        used[at.person, at.block] = used.get((at.person, at.block), 0) + j.hours
        if j.skill not in p.can:
            out.append(f"{p.name} is not cleared for {j.skill} ({i})")
        if day in p.away:
            out.append(f"{p.name} is away on {day} ({i})")
        if (j.where == "window") != (at.block in windows):
            out.append(f"{i} is in the wrong kind of slot")
        elif j.where == "window" and not {"any", j.system} & set(windows[at.block].systems):
            out.append(f"the {at.block} is not for {j.system} ({i})")
        if ORDER.index(at.block) < ORDER.index(j.not_before):
            out.append(f"{i} starts too early")
        for a in j.after:
            if a not in places or ORDER.index(places[a].block) >= ORDER.index(at.block):
                out.append(f"{i} runs before {a} is done")
        for a in j.apart:
            if a in places and places[a].block == at.block:
                out.append(f"{i} and {a} are in the same window")
    for (name, block), hours in used.items():
        room = windows[block].hours if block in windows else _desk(week, people[name], block)
        if hours > room + 0.006:
            out.append(f"{name} has {hours} h of work in {block}, and {room} h")
    for name, p in people.items():
        n = len({b for (who, b) in used if who == name and b in windows})
        if n > p.windows:
            out.append(f"{name} works {n} windows, agreed {p.windows}")
    return out
