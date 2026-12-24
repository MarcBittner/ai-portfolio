"""Works out which van serves which order tonight when some bags reach the hub after the vans should have left.

Each van's stops are searched in every order that keeps the windows, with one return to the hub at any point.
Keeping an on-time customer always counts more than rescuing any number of late orders.
"""
from collections.abc import Callable
from dataclasses import dataclass, field

HUB = ""  # no order can have an empty name
KEEP, RESCUE, PART = 10_000, 100, 40
WIDTH = 1500  # routes kept for each number of stops; a night within this is searched completely
ENDS = 400
SHARED = 8  # with more late orders than this, each stays with the van it was planned for


@dataclass(frozen=True)
class Job:
    order: str
    van: str
    start: int  # window, minutes after midnight
    end: int
    ready: int | None = None  # when the last late bag reaches the hub; None when nothing is late
    part: bool = False  # some bags are ready and the customer takes them first


@dataclass(frozen=True)
class Van:
    name: str
    leaves: int
    ends: int


@dataclass(frozen=True)
class Step:
    kind: str  # load or stop
    at: int
    order: str = ""
    part: bool = False


@dataclass
class Plan:
    vans: dict[str, list[Step]]
    partial: list[str]
    moved: list[str]
    complete: bool = True
    finish: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class _Route:
    score: int
    at: int
    here: str
    steps: tuple[Step, ...]
    done: frozenset
    level: int | None  # the time up to which late bags are on the van; None before the return


def plan(jobs: list[Job], vans: list[Van], travel: Callable[[str, str], float], mode: str = "return",
         stop: int = 4, load: int = 5) -> Plan:
    """mode: "go" leaves without the late bags, "hold" waits for them, "return" may come back for them once."""
    late = {j.order for j in jobs if j.ready is not None}
    shared = len(late) <= SHARED
    complete = shared or len(vans) == 1
    merged: dict[tuple, tuple] = {(): (0, 0, {})}  # late orders taken so far -> score, minutes, route of each van
    for van in vans:
        mine = [j for j in jobs if j.van == van.name or (shared and j.order in late)]
        routes, whole = _routes(mine, van, travel, mode, stop, load)
        complete &= whole
        nxt: dict[tuple, tuple] = {}
        for taken, (score, minutes, picked) in merged.items():
            for r in routes:
                extra = r.done & late
                if extra & set(taken):
                    continue
                key = tuple(sorted((*taken, *extra)))
                rank = (score + r.score, -(minutes + r.at))
                if key not in nxt or rank > (nxt[key][0], -nxt[key][1]):
                    nxt[key] = (rank[0], -rank[1], picked | {van.name: r})
        merged = dict(sorted(nxt.items(), key=lambda kv: (-kv[1][0], kv[1][1]))[:ENDS])
    best = max(merged.values(), key=lambda v: (v[0], -v[1]))[2]
    done = set().union(*(r.done for r in best.values())) if best else set()
    return Plan(vans={v: list(r.steps) for v, r in best.items()},
                partial=sorted(s.order for r in best.values() for s in r.steps if s.part),
                moved=sorted(j.order for j in jobs if j.order not in done), complete=complete,
                finish={v: round(r.at + travel(r.here, HUB)) for v, r in best.items()})


def _routes(jobs: list[Job], van: Van, travel, mode: str, stop: int, load: int) -> tuple[list[_Route], bool]:
    levels = sorted({j.ready for j in jobs if j.ready is not None})
    if mode == "hold" and levels:
        at = max(van.leaves, levels[-1] + load)
        layer = [_Route(0, at, HUB, (Step("load", at),), frozenset(), levels[-1])]
    else:
        layer = [_Route(0, van.leaves, HUB, (Step("load", van.leaves),), frozenset(), None)]
    if mode == "return":
        layer += [r for start in layer for r in _back(start, levels, van, travel, load)]
    ends, whole = list(layer), True
    for _ in jobs:
        found: dict[tuple, _Route] = {}

        def offer(r: _Route) -> None:
            key = (r.done, r.here, r.level, r.score)
            if key not in found or r.at < found[key].at:
                found[key] = r

        for r in layer:
            for j in jobs:
                if j.order in r.done:
                    continue
                full = j.ready is None or (r.level is not None and j.ready <= r.level)
                if not full and not j.part:
                    continue
                at = max(r.at + travel(r.here, j.order), j.start)
                if at > j.end or at + stop + travel(j.order, HUB) > van.ends:
                    continue
                score = r.score + (KEEP if j.ready is None else RESCUE if full else PART)
                n = _Route(score, at + stop, j.order, (*r.steps, Step("stop", round(at), j.order, not full)),
                           r.done | {j.order}, r.level)
                offer(n)
                if mode == "return" and n.level is None:
                    for b in _back(n, levels, van, travel, load):
                        offer(b)
        layer = sorted(found.values(), key=lambda r: (-r.score, r.at))
        whole &= len(layer) <= WIDTH
        layer = layer[:WIDTH]
        ends += layer
        if not layer:
            break
    best: dict[frozenset, _Route] = {}
    late = {j.order for j in jobs if j.ready is not None}
    for r in ends:
        key = r.done & late
        if key not in best or (r.score, -r.at) > (best[key].score, -best[key].at):
            best[key] = r
    ranked = sorted(best.values(), key=lambda r: (-r.score, r.at))
    # The route without any late order must stay in the list: the other vans may take them all.
    return ranked[:ENDS] + [r for r in ranked[ENDS:] if not r.done & late], whole


def _back(r: _Route, levels: list[int], van: Van, travel, load: int) -> list[_Route]:
    home = r.at + travel(r.here, HUB) if r.here != HUB else r.at
    out = []
    for ready in levels:
        at = max(home, ready) + load
        if at <= van.ends:
            steps = r.steps[:-1] if r.here == HUB else r.steps  # waiting at the hub is one load, not two
            out.append(_Route(r.score, at, HUB, (*steps, Step("load", round(at))), r.done, ready))
    return out
