"""Finds the order that is safe and fits the window, says why the rest waits, and unwinds a step that failed."""

import re
from dataclasses import replace

from .world import Finding, World

RANKS = ("must", "should", "could")


class Clock:
    """Who is free when. One engineer runs one change at a time, and one cluster takes one change at a time."""

    def __init__(self, world: World, start: int = 0):
        window = world.space["window"]
        self.world, self.minutes = world, window["minutes"]
        self.empty = ((start,) * window["engineers"], (), start)

    def place(self, state, applied: int, i: int, waits_elsewhere: bool):
        """(new state, start, end, time by which it could still be undone)"""
        lanes, clusters, latest = state
        change, busy = self.world.changes[i], dict(clusters)
        # Starts never go backwards, so the order on the page is also the order on the clock.
        start = max(lanes[0], latest, busy.get(change["cluster"], 0))
        if waits_elsewhere:
            start = max(start, *lanes, *busy.values())
        end = start + self.world.minutes(applied, i)
        busy[change["cluster"]] = end
        lanes = tuple(sorted((*lanes[1:], end)))
        return (lanes, tuple(sorted(busy.items())), start), start, end, end + change["undo_minutes"]


def breaks(world: World, applied: int, i: int) -> list[Finding]:
    return [f for f in world.check(applied, i) if f.level == "break"]


def needs(world: World, base: int, applied: int, i: int) -> list[tuple[int, str]]:
    """The changes that must run before i, each with the reason."""
    out = []
    for j in world.members(applied & ~base):
        without = applied & ~(1 << j)
        first = breaks(world, without, i)
        later = [] if breaks(world, without, j) else breaks(world, without | 1 << i, j)
        stale = [f for f in world.check(applied, i) if f.rule == "stale" and world.changes[j]["id"] in f.others]
        if first:
            out.append((j, f"Otherwise: {first[0].title}."))
        elif later:
            out.append((j, f"Otherwise {world.changes[j]['id']} fails: {later[0].title}."))
        elif stale:
            out.append((j, "They share one Terraform state, so they cannot overlap."))
    return out


def elsewhere(world: World, before: list, i: int) -> bool:
    return any(world.changes[j]["cluster"] != world.changes[i]["cluster"] for j, _ in before)


def search(world: World, base: int, start: int, out: int) -> tuple[int, ...]:
    """Every reachable set of changes, grown one safe step at a time. Best is most musts, then shoulds, then coulds,
    then the earliest finish."""
    clock = Clock(world, start)
    total = len(world.changes)
    order = sorted((i for i in range(total) if not (base | out) >> i & 1), key=lambda i: (bool(world.effects[i].one_way), i))
    ranks = [RANKS.index(c["priority"]) for c in world.changes]
    layer, best, best_score = {base: [(clock.empty, ())]}, (), None
    waits = {}
    while layer:
        following = {}
        for applied, state, path in ((a, s, p) for a, found in layer.items() for s, p in found):
            score = [0, 0, 0]
            for i in path:
                score[ranks[i]] += 1
            rated = (*(-s for s in score), max(state[0]))
            if best_score is None or rated < best_score:
                best, best_score = path, rated
            for i in order:
                if applied >> i & 1 or breaks(world, applied, i):
                    continue
                if (applied, i) not in waits:
                    waits[applied, i] = elsewhere(world, needs(world, base, applied, i), i)
                after, _, _, safe = clock.place(state, applied, i, waits[applied, i])
                if safe <= clock.minutes:
                    keep_best(following.setdefault(applied | 1 << i, []), after, (*path, i))
        layer = following
    return in_queue_order(world, base, clock, best, max(best_score[-1], start), waits)


def in_queue_order(world: World, base: int, clock: Clock, path, finish: int, waits: dict) -> tuple[int, ...]:
    """Many orders of the same changes finish equally early. Take the one closest to the queue, with one-way changes
    as late as they can go, so that the way back stays open longest."""
    wanted = sorted(path, key=lambda i: (bool(world.effects[i].one_way), i))
    goal, dead = base | sum(1 << i for i in path), {}

    def finish_from(applied, state):
        if applied == goal:
            return ()
        if any(no_later(d, state) for d in dead.get(applied, [])):
            return None
        for i in wanted:
            if applied >> i & 1 or breaks(world, applied, i):
                continue
            if (applied, i) not in waits:
                waits[applied, i] = elsewhere(world, needs(world, base, applied, i), i)
            after, _, end, safe = clock.place(state, applied, i, waits[applied, i])
            if safe > clock.minutes or end > finish:
                continue
            rest = finish_from(applied | 1 << i, after)
            if rest is not None:
                return (i, *rest)
        dead.setdefault(applied, []).append(state)
        return None

    return finish_from(base, clock.empty)


def no_later(one, other) -> bool:
    """Everybody is free at least as early in `one`. Both ran the same changes, so whatever can follow `other` can
    follow `one` just as soon, and `other` need not be explored."""
    return (one[2] <= other[2] and all(a <= b for a, b in zip(one[0], other[0], strict=True))
            and all(a[1] <= b[1] for a, b in zip(one[1], other[1], strict=True)))


def keep_best(found: list, state, path):
    if any(no_later(s, state) for s, _ in found):
        return
    found[:] = [(s, p) for s, p in found if not no_later(state, s)]
    found.append((state, path))


def late(world: World, i: int, safe: int) -> Finding:
    change, window = world.changes[i], world.space["window"]["minutes"]
    return Finding("late", "Not enough window left to undo it",
                   f"It would be done and undone {safe} minutes in, and the window closes at {window}. It takes "
                   f"{change['minutes']} minutes to run and {change['undo_minutes']} to take back.",
                   "Lengthen the window, add an engineer, or drop something of the same rank.")


def lay_out(world: World, base: int, start: int, path) -> list[dict]:
    clock, applied, out = Clock(world, start), base, []
    state = clock.empty
    for i in path:
        before = needs(world, base, applied, i)
        state, begin, end, safe = clock.place(state, applied, i, elsewhere(world, before, i))
        out.append({
            "id": world.changes[i]["id"], "start": begin, "end": end, "safe_until": safe,
            "one_way": [reason for reason, _ in world.effects[i].one_way],
            "after": [{"id": world.changes[j]["id"], "why": why} for j, why in before],
            "findings": [f.public() for f in world.check(applied, i)],
        })
        applied |= 1 << i
    return out


def why_held(world: World, base: int, start: int, path, i: int) -> list[dict]:
    """Try the change at every place in the plan, last place first, and keep each different thing that goes wrong."""
    found = {}
    for place in range(len(path), -1, -1):
        trial, applied, clock = (*path[:place], i, *path[place:]), base, Clock(world, start)
        state, hit = clock.empty, None
        for j in trial:
            bad = breaks(world, applied, j)
            state, _, _, safe = clock.place(state, applied, j, elsewhere(world, needs(world, base, applied, j), j))
            if bad:
                hit = (j, bad[0])
                break
            if safe > clock.minutes and hit is None:
                hit = (j, late(world, j, safe))
            applied |= 1 << j
        if hit is None:  # only possible when the clock let it in here but not in the search's order
            continue
        j, finding = hit
        where = "last" if place == len(path) else "first" if place == 0 else f"after {world.changes[path[place - 1]]['id']}"
        found.setdefault((j, finding.rule, finding.title), {
            "place": where, "hits": world.changes[j]["id"], "finding": finding.public()})
    return list(found.values())


def next_window(world: World, applied: int, i: int, failed: bool) -> dict:
    """Would it run on its own next time, when tonight's releases have proved themselves?"""
    left = [f for f in breaks(world, applied, i) if f.rule != "lock"]
    if not left:
        if failed:
            return {"clear": False, "text": "Nothing else blocks it next time. Find out why it failed first."}
        return {"clear": True, "text": "Clear to run in the next window as it is."}
    # Tonight's changes are in by then, so running before one of them is no longer on offer.
    fix = re.sub(r"^Run it before \S+, or change", "Change", left[0].fix)
    return {"clear": False, "text": f"Still blocked next time: {left[0].title}. {fix}"}


def queue_run(world: World, base: int, start: int, out: int) -> list[dict]:
    """The queue in the order it was handed in, carrying on past each problem to show them all."""
    applied, steps, clock = base, [], Clock(world, start)
    state = clock.empty
    for i, change in enumerate(world.changes):
        if (base | out) >> i & 1:
            continue
        findings = list(world.check(applied, i))
        state, begin, end, safe = clock.place(state, applied, i, False)
        if safe > clock.minutes:
            findings.append(late(world, i, safe))
        steps.append({"id": change["id"], "start": begin, "end": end, "safe_until": safe,
                      "one_way": [reason for reason, _ in world.effects[i].one_way],
                      "findings": [f.public() for f in findings]})
        applied |= 1 << i
    return steps


def assess(space: dict, applied=(), clock: int = 0, out=()) -> dict:
    world = World(space)
    base, gone = world.mask(applied), world.mask(out)
    queue = queue_run(world, base, clock, gone)
    path = search(world, base, clock, gone)
    final = base | sum(1 << i for i in path)
    held = []
    for i, change in enumerate(world.changes):
        if final >> i & 1:
            continue
        if gone >> i & 1:
            reason = Finding("out", "Taken back tonight", "It failed or was unwound in this window.",
                             "Find the cause before it is queued again.")
            reasons = [{"place": "last", "hits": change["id"], "finding": reason.public()}]
        else:
            reasons = why_held(world, base, clock, path, i)
        held.append({"id": change["id"], "reasons": reasons, "next": next_window(world, final, i, bool(gone >> i & 1))})
    return {"queue": queue, "queue_breaks": sum(any(f["level"] == "break" for f in s["findings"]) for s in queue),
            "plan": {"go": lay_out(world, base, clock, path), "hold": held}}


def recover(space: dict, applied, failed: str, clock: int) -> dict:
    """The failed step counts as half applied, so it has to come out before anything else goes in."""
    world = World(space)
    state, target = world.mask([*applied, failed]), world.index[failed]
    path = world.way_back(state, target)
    if path is None:
        why = world.why_stuck(state, target)
        others = []
        for i in world.members(state & ~(1 << target)):
            back = world.way_back(state, i)
            left = state & ~sum(1 << j for j in {*(back or ()), target})
            repairable = back is not None and not breaks(world, left, target)
            others.append({"id": world.changes[i]["id"], "way_back": repairable})
        return {"possible": False, "why": why.detail, "evidence": [e.__dict__ for e in replace(why).evidence],
                "undo": [], "applied": list(applied), "clock": clock, "others": others}
    undo, at = [], clock
    for i in path:
        change = world.changes[i]
        reason = "The step that failed." if i == target else ""
        if i != target:
            blocked = world.undo_findings(state, target)
            reason = blocked[0].title if blocked else "It has to come out first."
        undo.append({"id": change["id"], "start": at, "end": at + change["undo_minutes"], "why": reason})
        at += change["undo_minutes"]
        state &= ~(1 << i)
    left = [world.changes[i]["id"] for i in world.members(state)]
    return {"possible": True, "why": "", "evidence": [], "undo": undo, "applied": left, "clock": at, "others": []}
