"""Plays the start after a blackout: who becomes ready when, who never does, and which loop holds them."""
from math import inf

from .rules import PHASES, Need

DEFAULT_SECONDS = 60
# First gap and longest gap in seconds between two tries. Kubernetes doubles the gap after each failed try.
RETRY = {"admission": (0.005, 1000), "mount": (0.5, 122), "init_image": (10, 300), "image": (10, 300)}


def next_try(phase: str, start: float, ready: float) -> float:
    """The first try at or after `ready`. Something that comes up between two tries is not noticed until the next one."""
    if ready <= start or phase not in RETRY:
        return max(start, ready)
    if ready == inf:
        return inf
    gap, longest = RETRY[phase]
    t = start
    while t < ready:
        t += gap
        gap = min(gap * 2, longest)
    return t


def _steps(mine: list[Need], ready: dict[str, float]) -> list[dict]:
    t, steps = 0.0, []
    for phase in PHASES:
        waits = [(min(ready[x] for x in n.on), n) for n in mine if n.phase == phase]
        if not waits:
            continue
        up, last = max(waits, key=lambda x: x[0])
        end = next_try(phase, t, up)
        if end > t:
            steps.append({"phase": phase, "from": t, "up": max(t, up), "to": end, "on": list(last.on), "rule": last.rule, "why": last.why, "line": last.line})
        t = end
        if t == inf:
            break
    return steps


def play(workloads: list[str], needs: list[Need], seconds: dict[str, float]) -> tuple[dict[str, float], dict[str, list[dict]]]:
    by = {w: [n for n in needs if n.who == w] for w in workloads}
    ready = dict.fromkeys(workloads, inf)
    changed = True
    while changed:
        changed = False
        for w in workloads:
            steps = _steps(by[w], ready)
            t = (steps[-1]["to"] if steps else 0.0) + seconds.get(w, DEFAULT_SECONDS)
            if t < ready[w]:
                ready[w], changed = t, True
    return ready, {w: _steps(by[w], ready) for w in workloads}


def loops(needs: list[Need], ready: dict[str, float]) -> list[dict]:
    """Groups that wait for each other. A workload that only waits behind a group is not part of it."""
    stuck = {w for w, t in ready.items() if t == inf}
    holds = [n for n in needs if n.who in stuck and all(x in stuck for x in n.on)]
    reach: dict[str, set[str]] = {}
    for w in stuck:
        seen, todo = set(), [w]
        while todo:
            at = todo.pop()
            for n in holds:
                if n.who == at:
                    todo += [x for x in n.on if x not in seen]
                    seen.update(n.on)
        reach[w] = seen
    out, done = [], set()
    for w in ready:
        if w in stuck and w in reach[w] and w not in done:
            group = [x for x in ready if x in reach[w] and w in reach.get(x, ())]
            done.update(group)
            links = [n for n in holds if n.who in group and any(x in group for x in n.on)]
            links.sort(key=lambda n: (n.who not in n.on, group.index(n.who)))
            behind = [x for x in ready if x in stuck and x not in group and reach[x] & set(group)]
            out.append({"members": group, "links": links, "behind": behind})
    # A loop that itself waits behind another one comes later, because it opens only when that one does.
    return sorted(out, key=lambda g: sum(bool(set(g["members"]) & set(o["behind"])) for o in out))


def to_cut(loop: dict) -> list[Need]:
    """The links of the shortest way round: whatever opens the loop must cut one of them.

    That does not hold where one of several workloads would do, so then all links of the loop are returned.
    """
    links = loop["links"]
    best = links
    if any(len(n.on) > 1 for n in links):
        return links
    for first in links:
        paths, seen = [[first]], set(first.on)
        while paths:
            path = paths.pop(0)
            at = path[-1].on[0]
            if at == first.who:
                best = min(best, path, key=len)
                break
            for n in links:
                if n.who == at and (n.on[0] == first.who or n.on[0] not in seen):
                    seen.add(n.on[0])
                    paths.append([*path, n])
    return best
