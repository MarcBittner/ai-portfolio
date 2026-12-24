"""Plays one evening in 15-second steps: demand, autoscaler, scheduler, nodes, quota and database connections."""
from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, field
from functools import lru_cache

from .demand import FIRST, LAST, demand
from .model import TICK, Service, Wave, World, up

LEAD = 60  # quiet minutes before the first sale, so that scheduled changes are visible
SHORT = 0.99  # a minute is bad when less than 99% of its demand is served


@dataclass(frozen=True)
class Point:
    minute: int
    demand: float
    needed: int
    ready: int
    replicas: int
    short: bool


@dataclass
class Outcome:
    bad_minutes: float = 0.0
    first_bad: float | None = None
    worst_short: float = 0.0
    turned_away: float = 0.0
    cause: str | None = None
    causes: dict[str, float] = field(default_factory=dict)
    peak: int = 0
    timeline: list[Point] = field(default_factory=list)


@dataclass
class Night:
    services: dict[str, Outcome]
    cost: float
    hours: float
    peak_nodes: int
    peak_connections: dict[str, int]

    def __getitem__(self, name: str) -> Outcome:
        return self.services[name]


def window(waves: tuple[Wave, ...]) -> tuple[int, int]:
    return min(w.at for w in waves) + FIRST - LEAD, max(w.at for w in waves) + LAST + 15


@lru_cache(maxsize=256)
def curve(signal: str | None, waves: tuple[Wave, ...], turnout: float) -> tuple[float, ...]:
    a, b = window(waves)
    return tuple(demand(signal, waves, a + i * TICK / 60, turnout) for i in range((b - a) * 60 // TICK))


class _State:
    def __init__(self, s: Service, load, start: int):
        self.s, self.load = s, load
        self.replicas = 0 if s.paused else s.min
        self.ready = self.refused = self.in_start = 0
        self.starting: deque[list[int]] = deque()
        self.asks: deque[tuple[int, int]] = deque()
        self.low_asks: deque[tuple[int, int]] = deque()
        self.past = deque([self.replicas], maxlen=max(r.period for r in s.rates) // TICK + 1 if s.rates else 1)
        self.out = Outcome()
        self.still: tuple | None = None
        self.carry = s.burst / s.target
        self.floors = [((f.start - start) * 60 // TICK, (f.end - start) * 60 // TICK, f.replicas) for f in s.floors]

    @property
    def pending(self) -> int:
        return self.replicas - self.ready - self.refused - self.in_start

    def scale(self, tick: int, load: float) -> None:
        s = self.s
        floor = s.min
        for a, b, n in self.floors:
            if a <= tick < b and n > floor:
                floor = n
        # Nothing moved since the last step and no older request is waiting to expire: same answer again.
        now = (load, self.ready, self.replicas, floor)
        if now == self.still and len(self.asks) < 2 and not self.low_asks:
            if self.asks:
                self.asks[0] = (tick, self.asks[0][1])
            return
        self.still = now
        want = self.replicas
        if s.signal and self.ready:
            # CPU cannot read above its limit, so the metric hides the requests that were turned away.
            ratio = min(load / (self.ready * s.per_pod), 1.0) * self.carry
            if ratio > 1.1 or ratio < 0.9:
                want = up(self.ready * ratio)
                if ratio > 1:
                    want = max(want, self.replicas)
        want = max(want, floor)
        if s.down_window:
            # Scale down only to the highest count asked for during the whole window.
            while self.asks and self.asks[-1][1] <= want:
                self.asks.pop()
            self.asks.append((tick, want))
            while len(self.asks) > 1 and self.asks[0][0] <= tick - s.down_window // TICK:
                self.asks.popleft()
            if want < self.replicas:
                want = min(self.replicas, self.asks[0][1])
        if s.up_window:
            self.low_asks.append((tick, want))
            while len(self.low_asks) > 1 and self.low_asks[0][0] <= tick - s.up_window // TICK:
                self.low_asks.popleft()
            if want > self.replicas:
                want = max(self.replicas, min(n for _, n in self.low_asks))
        want = min(want, s.max)
        if want > self.replicas:
            self.still = None  # a rate limit can lift with time alone
            limits = []
            for r in s.rates:
                before = self.past[-min(len(self.past), r.period // TICK)]
                limits.append(before + r.value if r.kind == "Pods" else up(before * (1 + r.value / 100)))
            if limits:
                want = max(self.replicas, min(want, max(limits) if s.select == "Max" else min(limits)))
            elif s.select == "Disabled":
                want = self.replicas
        if want < self.replicas:
            self._drop(self.replicas - want)
        self.replicas = want

    def _drop(self, n: int) -> None:
        self.evict(n - min(n, self.pending))

    def evict(self, n: int) -> None:
        cut = min(n, self.refused)
        self.refused -= cut
        n -= cut
        while n and self.starting:
            cut = min(n, self.starting[-1][1])
            self.starting[-1][1] -= cut
            self.in_start -= cut
            n -= cut
            if not self.starting[-1][1]:
                self.starting.pop()
        self.ready -= n


def simulate(world: World, turnout: float = 1.0, detail: bool = True) -> Night:
    start, end = window(world.waves)
    c, p = world.cluster, world.policy
    ticks = (end - start) * 60 // TICK
    states = [_State(s, curve(s.signal, world.waves, turnout), start)
              for s in sorted(world.services, key=lambda s: (-s.priority, s.name))]
    room = {d.name: max(0, d.max_connections - p.db_reserved) for d in world.databases}
    peak_conns = dict.fromkeys(room, 0)
    size, limit = world.node_millicores(), world.node_limit()
    blocked = "node-max" if c.node_max * c.node_vcpu <= c.quota - p.vcpu_elsewhere else "quota"

    nodes = min(limit, max(c.node_min, up(sum(st.replicas * st.s.cpu for st in states) / size)))
    arriving: deque[tuple[int, int]] = deque()
    coming = 0
    node_need: deque[tuple[int, int]] = deque()
    node_ticks = 0
    peak_nodes = 0
    node_wait = max(1, round(p.node_ready_s / TICK))

    def admit() -> None:
        if tick_quiet and not any(st.refused for st in states):
            return
        used = dict.fromkeys(room, 0)
        for st in states:
            if st.s.db:
                used[st.s.db] += st.ready * st.s.pool
        for st in states:
            if st.refused:
                n = st.refused
                if st.s.db and st.s.pool:
                    n = min(n, max(0, room[st.s.db] - used[st.s.db]) // st.s.pool)
                    used[st.s.db] += n * st.s.pool
                st.ready += n
                st.refused -= n
        for d, n in used.items():
            peak_conns[d] = max(peak_conns[d], n)

    def place(tick: int, instant: bool = False) -> int:
        """Puts pending pods on free nodes, highest priority first. Returns the millicores still waiting."""
        free = nodes * size - sum((st.ready + st.refused + st.in_start) * st.s.cpu for st in states)
        waiting = 0
        # At the start, jobs that run all day already hold their nodes.
        for st in sorted(states, key=lambda st: st.s.signal is not None) if instant else states:
            pending = st.pending
            if pending <= 0:
                continue
            if st.s.preempts and nodes + coming >= limit:
                for low in reversed(states):
                    if low.s.priority >= st.s.priority or free >= pending * st.s.cpu:
                        break
                    n = min(low.ready + low.refused + low.in_start, up((pending * st.s.cpu - free) / low.s.cpu))
                    low.evict(n)
                    free += n * low.s.cpu
            n = min(pending, max(0, free) // st.s.cpu)
            if n:
                free -= n * st.s.cpu
                if instant:
                    st.refused += n
                else:
                    st.starting.append([tick + max(1, round(st.s.ready_s / TICK)), n])
                    st.in_start += n
            waiting += (pending - n) * st.s.cpu
        return max(0, waiting - max(0, free)) if waiting else 0

    tick_quiet = False
    place(0, instant=True)
    admit()

    ready: list[int] = []
    last: list[int] = []
    used = 0
    for tick in range(ticks):
        while arriving and arriving[0][0] <= tick:
            n = arriving.popleft()[1]
            nodes += n
            coming -= n
        tick_quiet = ready == [st.ready for st in states]
        for st in states:
            while st.starting and st.starting[0][0] <= tick:
                n = st.starting.popleft()[1]
                st.in_start -= n
                st.refused += n  # a started pod is ready once it holds its database connections
        admit()

        ready = [st.ready for st in states]
        full = nodes + coming >= limit
        for st in states:
            s, load = st.s, st.load[tick]
            served = min(load, st.ready * s.per_pod)
            short = load > 0 and served < SHORT * load
            if short:
                o = st.out
                o.bad_minutes += TICK / 60
                if o.first_bad is None:
                    o.first_bad = start + tick * TICK / 60
                o.worst_short = max(o.worst_short, load - served)
                if s.signal in ("starts", "tickets", "scans"):
                    o.turned_away += (load - served) * TICK / 60
                why = ("db" if st.refused else blocked if st.pending > 0 and full
                       else "slow" if st.in_start or st.pending > 0 or st.replicas < s.max else "max")
                o.causes[why] = o.causes.get(why, 0) + TICK / 60
            st.out.peak = max(st.out.peak, st.replicas)
            if detail and tick % 4 == 0:
                needed = up(load / s.per_pod) if s.signal else st.replicas
                st.out.timeline.append(Point(start + tick // 4, load, needed, st.ready, st.replicas, short))
            if not s.paused and (s.signal or st.floors):
                st.scale(tick, load)
            st.past.append(st.replicas)

        # `used` only moves when a pod count moved.
        counts = [st.replicas for st in states]
        busy = any(st.replicas != st.ready for st in states)
        waiting = place(tick) if busy else 0
        want = up(waiting / size) - coming
        if want > 0:
            n = min(want, limit - nodes - coming)
            if n > 0:
                arriving.append((tick + node_wait, n))
                coming += n
        if busy or counts != last:
            used = up(sum((st.ready + st.refused + st.in_start) * st.s.cpu for st in states) / size)
        last = [] if busy else counts
        while node_need and node_need[-1][1] <= used:
            node_need.pop()
        node_need.append((tick, used))
        while node_need[0][0] <= tick - 40:  # the cluster autoscaler removes a node after ten idle minutes
            node_need.popleft()
        if not waiting and not coming:
            nodes = min(nodes, max(c.node_min, node_need[0][1]))
        node_ticks += nodes + coming
        peak_nodes = max(peak_nodes, nodes + coming)

    for st in states:
        if st.out.causes:
            st.out.cause = Counter(st.out.causes).most_common(1)[0][0]
    hours = node_ticks * TICK / 3600
    return Night({st.s.name: st.out for st in states}, hours * c.node_vcpu * p.usd_per_vcpu_hour,
                 ticks * TICK / 3600, peak_nodes, peak_conns)
