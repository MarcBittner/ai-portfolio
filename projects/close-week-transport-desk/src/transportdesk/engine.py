"""Plans the imports before a freeze, and replays them to see what production would hold.

Two views of the same facts, kept apart on purpose: the planner reasons with rules between
transports, the simulation imports whole objects one after the other. tests/test_engine.py
checks that they agree.
"""

from dataclasses import dataclass, field

from .models import Desk, Transport

FIRST, SECOND_W, AFTER = 1, 2, 3
MAX_NODES = 250_000


@dataclass(frozen=True)
class Problem:
    kind: str  # carried, undone, missing, untested pair
    object: str
    change: str
    by: str


@dataclass
class Production:
    contents: dict[str, set[str]]
    problems: list[Problem] = field(default_factory=list)


@dataclass
class Plan:
    windows: dict[str, int]
    cost: int
    exact: bool = True


def in_release_order(desk: Desk) -> list[Transport]:
    return sorted(desk.queue, key=lambda t: t.released)


def window_date(desk: Desk, window: int):
    c = desk.calendar
    return {FIRST: c.first, SECOND_W: c.second, AFTER: c.reopen}[window]


def cost_of(desk: Desk, t: Transport, window: int) -> int:
    days = (window_date(desk, window) - desk.calendar.first).days
    return days * t.day_cost + (t.miss_cost if window == AFTER else 0)


def total_cost(desk: Desk, windows: dict[str, int]) -> int:
    return sum(cost_of(desk, t, windows.get(t.id, AFTER)) for t in desk.queue)


def blockers(desk: Desk, t: Transport, window: int) -> list[str]:
    """What keeps this transport out of this window whatever the others do."""
    if window == AFTER:
        return []
    day, out = window_date(desk, window), []
    if t.test == "failed":
        out.append("failed")
    if t.test == "open" and (t.test_due is None or t.test_due > day):
        out.append("open")
    approver = t.approver.strip().casefold()
    if not approver:
        out.append("no approver")
    elif approver == t.developer.casefold():
        out.append("own approval")
    if t.in_close and (desk.calendar.freeze - day).days < desk.calendar.nights:
        out.append("nights")
    if t.clean and window == FIRST:
        out.append("rebuild")
    return out


def hours_of(t: Transport) -> dict[str, int]:
    need = {t.watcher: t.watch_hours}
    if t.clean:
        need[t.developer] = need.get(t.developer, 0) + t.rework_hours
    return need


def used_hours(desk: Desk, windows: dict[str, int]) -> dict[str, int]:
    used = {p.name: 0 for p in desk.team}
    for t in desk.queue:
        if windows[t.id] != AFTER:
            for who, h in hours_of(t).items():
                used[who] += h
    return used


def undone_by(desk: Desk, t: Transport) -> list[str]:
    """Transports already live with a newer version of one of its objects."""
    return [p.id for p in desk.production if p.released > t.released and set(p.objects) & set(t.objects)]


def follows(desk: Desk, s: Transport, t: Transport) -> tuple[bool, bool]:
    """For s released before t: do they share an object, and was t built against an object of s?"""
    shared = bool(set(s.objects) & set(t.objects))
    live = {o for p in desk.production for o in p.objects}
    uses = {u for u in t.uses if u not in t.objects and not (t.clean and u in live)}
    return shared, bool(set(s.objects) & uses)


def best_plan(desk: Desk, force: str | None = None) -> Plan | None:
    """The cheapest plan that breaks nothing. With force, the cheapest one that includes that transport."""
    order = in_release_order(desk)
    options = []
    for t in order:
        fine = [w for w in (FIRST, SECOND_W) if not blockers(desk, t, w) and (t.clean or not undone_by(desk, t))]
        options.append(fine if t.id == force else [*fine, AFTER])
    if any(not o for o in options):
        return None
    links = [[(i, *follows(desk, s, t)) for i, s in enumerate(order[:n])] for n, t in enumerate(order)]
    links = [[x for x in row if x[1] or x[2]] for row in links]
    prices = [{w: cost_of(desk, t, w) for w in o} for t, o in zip(order, options, strict=True)]
    floor = [(0, 0)]
    for o, p in zip(reversed(options), reversed(prices), strict=True):
        floor.append((floor[-1][0] + min(p.values()), floor[-1][1] + min(o)))
    floor.reverse()
    left = {p.name: p.free for p in desk.team}
    matters = [[i for i in range(n) if any(x[0] == i for row in links[n:] for x in row)] for n in range(len(order) + 1)]
    seen: dict[tuple, tuple[int, int]] = {}
    best: tuple[tuple[int, int], list[int]] | None = None
    chosen: list[int] = []
    nodes = 0

    def allowed(n: int, w: int) -> bool:
        t = order[n]
        for i, shared, used in links[n]:
            ws = chosen[i]
            if used and ws > w:
                return False
            if shared and (order[i].clean or (ws == w if t.clean else ws > w)):
                # A rebuilt release needs a night of its own; an old one needs everything it carries.
                if order[i].clean and t.clean and ws != w:
                    continue
                return False
        return True

    def walk(n: int, cost: int, late: int) -> None:
        nonlocal best, nodes
        nodes += 1
        if nodes > MAX_NODES and best is not None:
            return
        if best is not None and (cost + floor[n][0], late + floor[n][1]) >= best[0]:
            return
        if n == len(order):
            best = ((cost, late), chosen.copy())
            return
        # The rest of the walk depends only on the hours left and on the choices a later transport looks at.
        state = (n, *left.values(), *(chosen[i] for i in matters[n]))
        if state in seen and seen[state] <= (cost, late):
            return
        seen[state] = (cost, late)
        need = hours_of(order[n])
        for w in options[n]:
            if w != AFTER:
                if not allowed(n, w) or any(left[who] < h for who, h in need.items()):
                    continue
                for who, h in need.items():
                    left[who] -= h
            chosen.append(w)
            walk(n + 1, cost + prices[n][w], late + w)
            chosen.pop()
            if w != AFTER:
                for who, h in need.items():
                    left[who] += h

    walk(0, 0, 0)
    if best is None:
        return None
    return Plan({t.id: w for t, w in zip(order, best[1], strict=True)}, best[0][0], nodes <= MAX_NODES)


def import_order(desk: Desk, windows: dict[str, int], window: int) -> list[Transport]:
    going = [t for t in in_release_order(desk) if windows.get(t.id, AFTER) == window]
    return sorted(going, key=lambda t: t.clean)


def simulate(desk: Desk, windows: dict[str, int]) -> Production:
    """Import whole objects in order. A release holds every change made to an object until then."""
    order = in_release_order(desk)
    contents: dict[str, set[str]] = {o: set() for x in [*desk.production, *desk.queue] for o in x.objects}
    for p in desk.production:
        for o in p.objects:
            contents[o].add(p.id)
    known = {o for p in desk.production for o in p.objects}
    imported = {p.id for p in desk.production}
    problems: list[Problem] = []
    for window in (FIRST, SECOND_W):
        before = {o: set(c) for o, c in contents.items()}
        going = import_order(desk, windows, window)
        for t in going:
            older = order[: order.index(t)]
            imported.add(t.id)
            for o in t.objects:
                if t.clean:
                    new = before[o] | {t.id}
                else:
                    new = {s.id for s in older if o in s.objects} | {t.id}
                    new |= {p.id for p in desk.production if o in p.objects and p.released <= t.released}
                problems += [Problem("carried", o, c, t.id) for c in sorted(new - imported)]
                problems += [Problem("undone", o, c, t.id) for c in sorted(contents[o] - new)]
                contents[o] = new
        for t in going:
            older = order[: order.index(t)]
            for u in t.uses:
                if u in t.objects or (t.clean and u in known):
                    continue
                kind = "untested pair" if contents.get(u) else "missing"
                problems += [Problem(kind, u, s.id, t.id) for s in older if u in s.objects and s.id not in contents[u]]
    return Production(contents, problems)
