"""One school, a list of changes, and what follows from them. Nothing is stored: the browser keeps the list."""

import json
from functools import lru_cache
from pathlib import Path

from .seat import Seating, seat
from .versions import today

SCHOOLS = Path(__file__).parent / "schools"
PAGE_SCHOOL = 3
MAX_CHANGES = 12


def load(seed):
    return json.loads((SCHOOLS / f"school-{seed}.json").read_text())


BASE = load(PAGE_SCHOOL)
TEACHERS = BASE["teachers"]
NAMES = {s["id"]: f"{s['name']} (grade {s['grade']})" for s in BASE["students"]}
WANTS = {s["id"]: s["wants"] for s in BASE["students"]}


class Refused(Exception):
    pass


def label(classes, class_id):
    course = classes[class_id]["course"]
    once = sum(c["course"] == course for c in classes.values()) == 1
    return course if once else class_id


def apply(school, change):
    """A new school with one change, or Refused with the reason in plain words."""
    classes = [dict(c) for c in school["classes"]]
    by_id = {c["id"]: c for c in classes}
    cls = by_id.get(change["class"])
    if not cls:
        raise Refused(f"There is no class {change['class']} in this timetable.")
    period = change["period"]
    if not 1 <= period <= school["periods"]:
        raise Refused("There is no such period.")
    move = change["type"] == "move"
    teacher = cls["teacher"] if move else change.get("teacher")
    if teacher is None or not 0 <= teacher < len(TEACHERS):
        raise Refused("Pick a teacher.")
    if move and period == cls["period"]:
        raise Refused(f"{cls['id']} is already in period {period}.")
    if TEACHERS[teacher]["dept"] != school["courses"][cls["course"]]["dept"]:
        raise Refused(f"{TEACHERS[teacher]['name']} does not teach {cls['course']}.")
    other = next((c for c in classes if c["teacher"] == teacher and c["period"] == period and (not move or c is not cls)), None)
    if other:
        raise Refused(f"Not possible: {TEACHERS[teacher]['name']} already teaches {other['id']} in period {period}.")
    if move:
        cls["period"] = period
    else:
        taken = set(by_id)
        new = change.get("new")
        if not new or new in taken or new[:-1] != cls["course"] + " " or not "A" <= new[-1] <= "Z":
            new = next(f"{cls['course']} {chr(65 + k)}" for k in range(26) if f"{cls['course']} {chr(65 + k)}" not in taken)
        classes.append({**cls, "id": new, "period": period, "teacher": teacher})
    return {**school, "classes": classes}


def key(changes):
    return tuple(json.dumps({k: c.get(k) for k in ("type", "class", "period", "teacher", "new")}, sort_keys=True) for c in changes)


@lru_cache(maxsize=256)
def state(keys):
    """(school, {student: class ids}) after the changes."""
    if not keys:
        return BASE, seat(BASE, today)
    school, seats = state(keys[:-1])
    after = apply(school, json.loads(keys[-1]))
    return after, seat(after, today, previous=seats)


def whole(seats):
    return sum(len(seats[s]) == len(WANTS[s]) for s in seats)


def courses(school, ids):
    by_id = {c["id"]: c["course"] for c in school["classes"]}
    return {by_id[i] for i in ids}


def teacher_load(school):
    load_ = [0] * len(TEACHERS)
    for c in school["classes"]:
        load_[c["teacher"]] += 1
    return load_


def over_size(school, seats):
    size = {c["id"]: c["size"] for c in school["classes"]}
    for ids in seats.values():
        for i in ids:
            size[i] -= 1
    return sorted(i for i, left in size.items() if left < 0)


def compare(changes, change):
    """The same students, one by one, before and after `change`."""
    school, seats = state(key(changes))
    after_school, after = state(key([*changes, change]))
    losers, gainers = [], []
    for s in sorted(seats):
        a, b = courses(school, seats[s]), courses(after_school, after[s])
        if a - b:
            losers.append({"id": s, "name": NAMES[s], "loses": sorted(a - b), "gets": sorted(b - a)})
        elif b - a:
            gainers.append({"id": s, "name": NAMES[s], "gets": sorted(b - a)})
    was, now = teacher_load(school), teacher_load(after_school)
    over = [{"name": t["name"], "classes": now[i], "limit": t["max"], "new": now[i] > was[i]} for i, t in enumerate(TEACHERS) if now[i] > t["max"]]
    return {
        "before": whole(seats),
        "after": whole(after),
        "losers": losers,
        "gainers": len(gainers),
        "over_load": over,
        "over_size": over_size(after_school, after),
    }


def describe(change):
    if change["type"] == "move":
        return f"Moved {change['class']} to period {change['period']}"
    return f"Added {change.get('new') or 'a class'} in period {change['period']} with {TEACHERS[change['teacher']]['name']}"


def record(changes):
    out = []
    for i, c in enumerate(changes):
        r = compare(changes[:i], c)
        out.append({"number": i + 1, "who": c.get("who", "Counselor"), "at": c.get("at", ""), "what": describe(c),
                    "before": r["before"], "after": r["after"], "gained": r["gainers"], "lost": len(r["losers"])})
    return out


def take(changes, change, who, at):
    if len(changes) >= MAX_CHANGES:
        raise Refused(f"This demo keeps {MAX_CHANGES} changes. Undo one, or reset.")
    school, _ = state(key(changes))
    after = apply(school, change)
    done = {k: change.get(k) for k in ("type", "class", "period", "teacher")}
    if change["type"] == "add":
        done["new"] = after["classes"][-1]["id"]
    return [*changes, {**done, "who": who, "at": at}]


def undo(changes, index):
    """The list without one change. Refused if a later change rests on it."""
    gone = changes[index]
    touched = gone.get("new") or gone["class"]
    rest = changes[:index]
    for j in range(index + 1, len(changes)):
        later = changes[j]
        why = None
        if touched in (later["class"], later.get("new")) or (gone["type"] == "move" and later["class"] == gone["class"]):
            why = f"it changes the same class, {touched}"
        else:
            try:
                school, _ = state(key(rest))
                apply(school, later)
            except Refused as e:
                why = str(e)
        if why:
            raise Refused(f"Change {j + 1} ({describe(later)}) rests on change {index + 1}: {why}. Nothing was undone. Undo change {j + 1} first.")
        rest = [*rest, later]
    return rest


def clashes(changes):
    school, seats = state(key(changes))
    classes = {c["id"]: c for c in school["classes"]}
    empty = Seating(school, today)
    once = {c: ids[0] for c, ids in empty.by_course.items() if len(ids) == 1}
    short = [s for s in sorted(seats) if len(seats[s]) < len(WANTS[s])]
    pairs, full, other = {}, [], []
    for s in short:
        mine = sorted(once[c] for c in WANTS[s] if c in once)
        hit = [(a, b) for i, a in enumerate(mine) for b in mine[i + 1:] if classes[a]["period"] == classes[b]["period"]]
        for pair in hit:
            pairs.setdefault(pair, []).append(s)
        if not hit:
            # no order of seating can help if the best with every class empty is still short
            (other if len(empty.best(s)) < len(WANTS[s]) else full).append(s)
    ranked = sorted(pairs, key=lambda p: (-len(pairs[p]), classes[p[0]]["period"], p))
    shown, covered = [], set()
    for pair in ranked:
        if len(shown) >= 6 and (2 * len(covered) > len(short) or len(shown) >= 10):
            break
        shown.append(pair)
        covered.update(pairs[pair])
    nodes = sorted({i for p in shown for i in p})
    lines = [{"a": a, "b": b, "period": classes[a]["period"], "students": len(pairs[(a, b)]),
              "names": f"{label(classes, a)} and {label(classes, b)}"} for a, b in shown]
    n, total = len(short), len(seats)
    if not n:
        text = f"All {total} students can get everything they asked for."
    else:
        text = f"{n} of {total} students cannot get everything they asked for."
        if 2 * len(covered) > n:
            text += f" Most of it comes from {len(nodes)} classes that are taught only once and lie in the same period."
        elif covered:
            text += f" For {len(covered)} of them it comes from {len(nodes)} classes that are taught only once and lie in the same period."
    return {
        "sentence": text,
        "short": n,
        "covered": len(covered),
        "in_pairs": len(set().union(*pairs.values())) if pairs else 0,
        "other_timing": len(other),
        "full": len(full),
        "nodes": [{"id": i, "name": label(classes, i), "period": classes[i]["period"]} for i in nodes],
        "lines": lines,
        "whole": whole(seats),
        "total": total,
    }


def behind(changes, a, b):
    school, seats = state(key(changes))
    classes = {c["id"]: c for c in school["classes"]}
    if a not in classes or b not in classes:
        raise Refused("That line is not in this timetable.")
    first, second = classes[a]["course"], classes[b]["course"]
    people = [s for s in sorted(seats) if first in WANTS[s] and second in WANTS[s] and len(seats[s]) < len(WANTS[s])]
    rows = []
    for s in people[:10]:
        have = courses(school, seats[s])
        missing = [c for c in WANTS[s] if c not in have]
        rows.append(f"{NAMES[s]} wants {first} and {second}, both only in period {classes[a]['period']}. Without: {', '.join(missing)}.")
    return {"rows": rows, "more": max(0, len(people) - 10), "count": len(people)}


def timetable(changes):
    school, seats = state(key(changes))
    roll = {c["id"]: 0 for c in school["classes"]}
    for ids in seats.values():
        for i in ids:
            roll[i] += 1
    return [{**c, "teacher_name": TEACHERS[c["teacher"]]["name"], "students": roll[c["id"]]} for c in sorted(school["classes"], key=lambda c: c["id"])]
