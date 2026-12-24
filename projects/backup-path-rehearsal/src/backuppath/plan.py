"""Rehearse maintenance windows: alone, and together with whatever else is down at the same time."""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field

from .network import Network, Window, show_clock
from .state import State, in_time
from .trace import Result, check

EVENING, MORNING = 18 * 60, 30 * 60
STEP = 15
DEADLINE = 12.0  # seconds one request may think


def deadline() -> float:
    return time.monotonic() + DEADLINE


@dataclass
class View:
    """One stretch of a window during which the same things are down."""

    start: int
    end: int
    down: frozenset[str]
    others: list[Window]
    broken: list[str] = field(default_factory=list)


@dataclass
class Verdict:
    window: Window
    status: str  # go | nogo | check
    views: list[View]
    alone_broken: list[str]
    clash: View | None
    already: list[str]
    unread: list[tuple[str, int, str]]
    loops: list[str]
    standing_loops: list[str]
    warnings: list[str]
    move_to: int | None = None

    @property
    def fails_alone(self) -> bool:
        return bool(self.alone_broken or self.loops)


class Rehearsal:
    def __init__(self, net: Network, until: float | None = None):
        self.net = net
        self._states: dict[tuple, State] = {}
        self._results: dict[tuple, dict[str, Result]] = {}
        self.until = until or deadline()

    def state(self, down=(), active: dict[str, str] | None = None) -> State:
        key = (frozenset(down), tuple(sorted((active or {}).items())))
        if key not in self._states:
            in_time(self.until)
            self._states[key] = State(self.net, down, active, self.until)
        return self._states[key]

    def results(self, down=(), active: dict[str, str] | None = None) -> dict[str, Result]:
        key = (frozenset(down), tuple(sorted((active or {}).items())))
        if key not in self._results:
            s = self.state(down, active)
            found = {}
            for x in self.net.services:
                in_time(self.until)
                found[x.name] = check(s, x)
            self._results[key] = found
        return self._results[key]

    def broken(self, down) -> list[str]:
        """Services that work before the window and not during it."""
        before = self.results()
        return [n for n, r in self.results(down).items() if not r.ok and before[n].ok]

    def views(self, w: Window) -> list[View]:
        others = [o for o in self.net.windows if o.id != w.id and o.start < w.end and w.start < o.end]
        cuts = sorted({w.start, w.end} | {t for o in others for t in (o.start, o.end) if w.start < t < w.end})
        out: list[View] = []
        for a, b in itertools.pairwise(cuts):
            here = [o for o in others if o.start < b and a < o.end]
            down = frozenset(w.down).union(*[o.down for o in here])
            out.append(View(a, b, down, here, self.broken(down)))
        return out

    def judge(self, w: Window, suggest: bool = True) -> Verdict:
        views = self.views(w)
        alone = self.broken(w.down)
        clash = next((v for v in views if v.others and set(v.broken) - set(alone)), None)
        already = [n for n, r in self.results().items() if not r.ok]
        used = {self.net.nodes[n] for x in views for r in self.results(x.down).values() for n in r.nodes() if n in self.net.nodes}
        unread = [(self.net.devices[d].file, no, t) for d in sorted(used) for no, t in self.net.devices[d].unread]
        state = self.state(w.down)
        standing = self.state().loops
        loops = list(dict.fromkeys(x for v in views for x in self.state(v.down).loops if x not in standing))
        warnings = [n for n in state.notes if n not in self.state().notes]
        for d in self.net.devices.values():
            now, then = self.state().active.get(d.name), state.active.get(d.name)
            if now != then and not d.stateful:
                warnings.append(
                    f"{d.name} has no 'failover link', so sessions are not copied: open connections drop once when it fails over"
                )
        status = "nogo" if alone or clash or loops or already or standing else "check" if unread else "go"
        v = Verdict(w, status, views, alone, clash, already, unread, loops, standing, warnings)
        if suggest and clash and not alone and not w.fixed:
            v.move_to = self.better_start(w)
        return v

    def better_start(self, w: Window) -> int | None:
        """The nearest start between 18:00 and 06:00 that breaks nothing; one without any overlap if there is one."""
        best = None
        for start in range(EVENING, MORNING - w.minutes + 1, STEP):
            moved = Window(w.id, w.title, start, w.minutes, w.down, w.fixed)
            views = self.views(moved)
            if any(v.broken for v in views):
                continue
            # Moving must not push the trouble onto a neighbour, which sees the same states, so checking our views is enough.
            rank = (any(v.others for v in views), abs(start - w.start), start)
            if best is None or rank < best:
                best = rank
        return best[2] if best else None


def headline(v: Verdict, net: Network) -> str:
    w = v.window
    what = " and ".join(w.down)
    span = f"{show_clock(w.start)} to {show_clock(w.end)}"
    if v.already:
        return f"{len(v.already)} of the services below fail before anything is touched. Fix that first."
    if v.standing_loops:
        return "The switches form a loop before anything is touched. Turn spanning tree back on first."
    if v.loops:
        return f"Do not start. With {what} down the switches form a loop."
    if v.alone_broken:
        guarded = {s.name for s in net.services if s.blocked}
        cut = [n for n in v.alone_broken if n not in guarded]
        opened = [n for n in v.alone_broken if n in guarded]
        parts = []
        if cut:
            parts.append(f"cuts {_count(len(cut), 'service')}")
        if opened:
            parts.append(f"opens {_count(len(opened), 'path')} that must stay blocked")
        return f"Do not start. Taking {what} down {' and '.join(parts)}."
    if v.clash:
        names = " and ".join(x for o in v.clash.others for x in o.down)
        at = f"{show_clock(v.clash.start)} to {show_clock(v.clash.end)}"
        if w.fixed:
            return f"Clash from {at}. {what} can go down alone and cannot be moved, so move the work on {names}."
        return f"Not at this time. {what} can go down alone, but from {at} {names} is down as well."
    if v.unread:
        return f"Passes on what could be read, but {_count(len(v.unread), 'config line')} on the way must be checked by hand."
    return f"Ready. Every service holds with {what} down from {span}."


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def judge_all(r: Rehearsal) -> list[Verdict]:
    return [r.judge(w) for w in r.net.windows]
