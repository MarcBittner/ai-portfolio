"""Turns a plan into reasons, moves a manager can make, and a list to send."""

from collections import defaultdict

from .engine import (
    AFTER,
    FIRST,
    SECOND_W,
    Plan,
    best_plan,
    blockers,
    hours_of,
    import_order,
    simulate,
    undone_by,
    used_hours,
    window_date,
)
from .models import Desk, Transport

STAND_IN = "Second approver, to be named"


def day(d) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def names(ids: list[str]) -> str:
    return ids[0] if len(ids) == 1 else ", ".join(ids[:-1]) + " and " + ids[-1]


def shared(a: Transport, b: Transport) -> list[str]:
    return [o for o in a.objects if o in b.objects]


def anyway_window(desk: Desk, plan: Plan, t: Transport) -> int:
    """The night on which this one could go at the earliest, beside what the plan imports."""
    below = [plan.windows[s.id] for s in built_on(desk, plan, t)]
    return SECOND_W if t.clean or (t.test == "open" and t.test_due == desk.calendar.second) or SECOND_W in below else FIRST


def own_reason(desk: Desk, t: Transport) -> str | None:
    found = blockers(desk, t, SECOND_W)
    if "nights" in found and not blockers(desk, t, FIRST):
        found = []
    second = day(desk.calendar.second)
    texts = {
        "failed": "Its test failed.",
        "open": f"Its test is still open on {second}" + (f", it is due on {day(t.test_due)}." if t.test_due else ", with no date."),
        "no approver": "Nobody has approved it.",
        "own approval": f"{t.developer} built it and approved it. Someone else must approve.",
        "nights": f"It runs in the close and would get fewer than {desk.calendar.nights} night runs before the freeze.",
    }
    return " ".join(texts[f] for f in found) or None


def waiting_reason(desk: Desk, plan: Plan, t: Transport) -> str:
    own = own_reason(desk, t)
    if own:
        return own
    if not t.clean and (fixes := undone_by(desk, t)):
        objects = {o for p in desk.production if p.id in fixes for o in p.objects if o in t.objects}
        return f"Released before {names(fixes)}, already live. Importing it would undo that change in {names(sorted(objects))}."
    window = anyway_window(desk, plan, t)
    problems = simulate(desk, {**plan.windows, t.id: window}).problems
    by_id = {x.id: x for x in desk.queue}
    carried = [p for p in problems if p.by == t.id and p.kind == "carried"]
    if carried:
        others = sorted({p.change for p in carried})
        out = [o for o in others if plan.windows[o] == AFTER]
        text = f"Its {carried[0].object} also holds the change of {names(others)}."
        if not out:
            return f"{text} {names(others)} {'is' if len(others) == 1 else 'are'} released again, so {t.id} must be too."
        ready = "is not ready" if own_reason(desk, by_id[out[0]]) else "is not going in"
        return f"{text} That would go live with it, and {out[0]} {ready}."
    needs = [p for p in problems if p.by == t.id and p.kind in ("missing", "untested pair")]
    if needs:
        n = needs[0]
        what = "is not in production yet" if n.kind == "missing" else "is older in production than the one it was tested with"
        return f"It uses {n.object}, which {what}. That comes with {n.change}, and {n.change} waits."
    clash = [x.id for x in desk.queue if x.id != t.id and shared(x, t) and plan.windows[x.id] != AFTER]
    used = used_hours(desk, plan.windows)
    for p in desk.team:
        need = hours_of(t).get(p.name, 0)
        if need > p.free - used[p.name]:
            taken = [x.id for x in desk.queue if plan.windows[x.id] != AFTER and hours_of(x).get(p.name)]
            text = f"It needs {need} h of {p.name}, who has {max(0, p.free - used[p.name])} h left."
            return text + (f" The plan gives the other hours to {names(taken)}, which costs less in total." if taken else "")
    if clash:
        return f"It shares an object with {names(clash)}, and taking both in this order would undo one of them."
    forced = best_plan(desk, force=t.id)
    pushed = [i for i, w in forced.windows.items() if w == AFTER and plan.windows[i] != AFTER] if forced else []
    return f"Taking it would push out {names(pushed)}, which costs more to delay." if pushed else "It fits no import together with the rest of the plan."


def built_on(desk: Desk, plan: Plan, t: Transport) -> list[Transport]:
    needs = set(t.uses) | (set() if t.clean else set(t.objects))
    return [s for s in desk.queue if s.id != t.id and s.released < t.released and plan.windows[s.id] != AFTER and needs & set(s.objects)]


def still_to_do(desk: Desk, plan: Plan, t: Transport) -> dict[str, list[str]]:
    """Tests, approvals and new releases the plan counts on, for this transport and all it is built on."""
    found: dict[str, set[str]] = {"tested": set(), "approved": set(), "released again": set()}
    look, seen = [t], {t.id}
    while look:
        x = look.pop()
        if x.test == "open":
            found["tested"].add(x.id)
        if x.approver == STAND_IN:
            found["approved"].add(x.id)
        if x.clean:
            found["released again"].add(x.id)
        below = [s for s in built_on(desk, plan, x) if s.id not in seen]
        seen |= {s.id for s in below}
        look += below
    return {what: sorted(ids) for what, ids in found.items() if ids}


def condition(desk: Desk, plan: Plan, t: Transport) -> str:
    todo, parts = still_to_do(desk, plan, t), []
    if tests := todo.get("tested"):
        what = "its test passes" if tests == [t.id] else f"the test of {names(tests)} passes" if len(tests) == 1 else f"the tests of {names(tests)} pass"
        parts.append(f"Only if {what} by {day(window_date(desk, plan.windows[t.id]))}.")
    developer = {x.id: x.developer for x in desk.queue}
    parts += [f"Only once someone other than {developer[i]} approves {'it' if i == t.id else i}." for i in todo.get("approved", [])]
    if others := [i for i in todo.get("released again", []) if i != t.id]:
        parts.append(f"Only once the new release of {names(others)} is ready.")
    return " ".join(parts)


def going_reason(desk: Desk, plan: Plan, t: Transport) -> str:
    window = plan.windows[t.id]
    parts = []
    if t.clean:
        parts.append(f"{t.developer} releases it again and has it retested and approved, {t.rework_hours} h, built on what production holds after the first night.")
    if below := built_on(desk, plan, t):
        parts.append(f"Goes after {names([x.id for x in below])}, which it is built on.")
    if text := condition(desk, plan, t):
        parts.append(text)
    if not parts:
        parts.append("Tested, approved, and it carries nothing else.")
    if t.in_close:
        nights = (desk.calendar.freeze - window_date(desk, window)).days
        parts.append(f"Gets {nights} night run{'s' if nights != 1 else ''} before the freeze.")
    return " ".join(parts)


def production_with(desk: Desk, plan: Plan, t: Transport) -> dict:
    """What its objects hold after the plan, or after importing it against the plan."""
    waits = plan.windows[t.id] == AFTER
    windows = {**plan.windows, t.id: anyway_window(desk, plan, t)} if waits else plan.windows
    then = simulate(desk, windows)
    live = {p.id for p in desk.production}
    now: dict[str, list[str]] = defaultdict(list)
    for p in sorted(desk.production, key=lambda p: p.released):
        for o in p.objects:
            now[o].append(p.id)
    order = {x.id: x.released for x in [*desk.production, *desk.queue]}
    objects = []
    for o in [*t.objects, *(u for u in t.uses if u not in t.objects)]:
        inside = sorted(then.contents.get(o, set()), key=lambda i: (order[i], i))
        lost = sorted({p.change for p in then.problems if p.kind == "undone" and p.object == o} - set(inside))
        objects.append({
            "object": o, "used_only": o not in t.objects, "now": now[o],
            "then": [{"id": i, "state": "live" if i in live else "carried" if windows[i] == AFTER else "new"} for i in inside]
            + [{"id": i, "state": "undone"} for i in lost],
        })
    return {"window": windows[t.id], "problems": [p.__dict__ for p in then.problems], "objects": objects}


def shortage(desk: Desk, plan: Plan, t: Transport) -> dict[str, int]:
    used = used_hours(desk, plan.windows)
    return {p.name: n for p in desk.team if (n := hours_of(t).get(p.name, 0) - (p.free - used[p.name])) > 0}


def apply_move(desk: Desk, kind: str, id: str, relief: dict[str, int] | None = None) -> Desk:
    new = desk.model_copy(deep=True)
    t = next((t for t in new.queue if t.id == id), None)
    if t is None:
        raise ValueError(f"{id} is not in the queue")
    if kind == "clean":
        t.clean = True
    elif kind == "test":
        t.test_due = new.calendar.second
    elif kind == "approval":
        t.approver = STAND_IN
    for p in new.team:
        if h := (relief or {}).get(p.name, 0):
            free = p.free + h
            p.incident_hours -= min(h, p.incident_hours)
            p.hours = free + p.close_hours + p.incident_hours
    return new


def describe(desk: Desk, kind: str, t: Transport, relief: dict[str, int]) -> str:
    incidents = {p.name: p.incident_hours for p in desk.team}
    help_ = " and ".join(f"take {h} h of incident work off {who}" if incidents[who] >= h else f"find {h} more hours of {who}"
                         for who, h in relief.items())
    if kind == "hours":
        return f"{help_[0].upper()}{help_[1:]}, for {t.id}"
    text = {
        "clean": f"Have {t.id} released again, built on production",
        "test": f"Get the test of {t.id} finished by {day(desk.calendar.second)}",
        "approval": f"Have someone other than {t.developer} approve {t.id}" if t.approver.strip() else f"Get {t.id} approved",
    }[kind]
    return f"{text}, and {help_}" if help_ else text


def moves(desk: Desk, plan: Plan) -> list[dict]:
    out, done = [], set()
    for t in desk.queue:
        if plan.windows[t.id] != AFTER or t.test == "failed":
            continue
        found = set(blockers(desk, t, SECOND_W))
        tries: list[tuple[str, dict[str, int]]] = []
        if not t.clean:
            tries.append(("clean", {}))
            rebuilt = apply_move(desk, "clean", t.id)
            short = shortage(rebuilt, best_plan(rebuilt), next(x for x in rebuilt.queue if x.id == t.id))
            if short.get(t.developer, 0) > 0:
                tries.append(("clean", {t.developer: short[t.developer]}))
        if "open" in found:
            tries.append(("test", {}))
        if found & {"no approver", "own approval"}:
            tries.append(("approval", {}))
        if not found and (short := shortage(desk, plan, t)):
            tries += [("hours", {who: h}) for who, h in short.items()]
            if len(short) > 1:
                tries.append(("hours", short))
        for kind, relief in tries:
            new = apply_move(desk, kind, t.id, relief)
            then = best_plan(new)
            if then.cost >= plan.cost or then.windows[t.id] == AFTER or (kind, t.id) in done:
                continue
            done.add((kind, t.id) if kind == "clean" else (kind, t.id, *relief))
            out.append({
                "kind": kind, "id": t.id, "relief": relief, "text": describe(desk, kind, t, relief), "saves": plan.cost - then.cost,
                "hours": t.rework_hours if kind == "clean" else 0, "who": t.developer if kind == "clean" else "",
                "into": [i for i, w in then.windows.items() if w != AFTER and plan.windows[i] == AFTER],
                "out": [i for i, w in then.windows.items() if w == AFTER and plan.windows[i] != AFTER],
            })
    return sorted(out, key=lambda m: (-m["saves"], m["hours"], m["id"]))


def release_again(desk: Desk, plan: Plan, t: Transport) -> list[str]:
    """Imports that will leave this waiting release older than production."""
    if plan.windows[t.id] != AFTER:
        return []
    later = [x.id for x in desk.queue if plan.windows[x.id] != AFTER and shared(x, t) and (x.clean or x.released > t.released)]
    return undone_by(desk, t) + later


def memo(desk: Desk, plan: Plan, rows: dict[str, dict]) -> str:
    c, lines = desk.calendar, [f"Transports to production before the freeze on {day(desk.calendar.freeze)}"]
    for window, date in ((FIRST, c.first), (SECOND_W, c.second)):
        going = import_order(desk, plan.windows, window)
        lines += ["", f"{day(date)}, in this order:" if going else f"{day(date)}: no import."]
        for n, t in enumerate(going, 1):
            extra = [f"{t.developer} releases it again and has it retested and approved first, {t.rework_hours} h."] if t.clean else []
            extra += [condition(desk, plan, t)]
            lines.append(" ".join(x for x in (f"{n}. {t.id} {t.title}.", *extra, f"{t.watcher} watches it, {t.watch_hours} h.") if x))
    waiting = [t for t in desk.queue if plan.windows[t.id] == AFTER]
    if waiting:
        lines += ["", f"After the close, from {day(c.reopen)}. Cost of waiting: ${plan.cost:,}."]
        for t in waiting:
            again = rows[t.id]["release_again"]
            note = f" Before its import, release it again: {names(again)} will be newer in production." if again else ""
            lines.append(f"- {t.id} {t.title}. {rows[t.id]['why']}{note}")
    return "\n".join(lines)


def review(desk: Desk) -> dict:
    plan = best_plan(desk)
    rows = []
    for t in sorted(desk.queue, key=lambda t: t.released):
        w = plan.windows[t.id]
        waits = w == AFTER
        rows.append({
            "id": t.id, "window": w, "why": waiting_reason(desk, plan, t) if waits else going_reason(desk, plan, t),
            "cost": (window_date(desk, w) - desk.calendar.first).days * t.day_cost + (t.miss_cost if waits else 0),
            "needs": [] if waits else list(still_to_do(desk, plan, t)),
            "release_again": release_again(desk, plan, t), "production": production_with(desk, plan, t),
        })
    used = used_hours(desk, plan.windows)
    check = simulate(desk, plan.windows)
    return {
        "cost": plan.cost, "exact": plan.exact, "transports": rows, "moves": moves(desk, plan),
        "team": [{"name": p.name, "free": p.free, "used": used[p.name]} for p in desk.team],
        "problems": len(check.problems), "memo": memo(desk, plan, {r["id"]: r for r in rows}),
    }
