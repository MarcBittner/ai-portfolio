"""Finds the smallest set of changes that carries the evening and can still land before the change freeze."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta
from functools import lru_cache
from time import monotonic
from zoneinfo import ZoneInfo

from .model import Cluster, Floor, InputError, Service, World, up
from .simulate import Night, curve, simulate, window

QUARTER = 15
MOST = 300  # percent of the expected turnout
PATIENCE = 25  # seconds of planning before giving up
MARGIN = 15  # minutes a scheduled floor is ready before it is needed
LEVER = {"max": "autoscaling", "prewarm": "autoscaling", "cap": "autoscaling"}


@dataclass
class Change:
    id: str
    kind: str
    target: str
    before: int
    after: int
    floor: Floor | None = None
    if_skipped: dict = field(default_factory=dict)  # on the night with headroom
    if_skipped_expected: dict = field(default_factory=dict)

    @property
    def lever(self) -> str:
        return LEVER.get(self.kind, self.kind)


@dataclass(frozen=True)
class Closed:
    """A change that would have helped but is not possible."""
    id: str
    kind: str
    target: str
    reason: str  # late or refused


@dataclass
class Plan:
    world: World
    changes: list[Change]
    closed: list[Closed]


# --- calendar -------------------------------------------------------------------------------------

def _back(d: datetime, days: int) -> datetime:
    while d.weekday() > 4:
        d -= timedelta(days=1)
    while days:
        d -= timedelta(days=1)
        days -= d.weekday() < 5
    return d


def decision_days(world: World) -> list[datetime]:
    nine = datetime.combine(world.day, time(9), ZoneInfo(world.policy.time_zone))
    return [_back(nine, n) for n in range(4, -1, -1)]


def freeze(world: World) -> datetime:
    midnight = datetime.combine(world.day, time(0), ZoneInfo(world.policy.time_zone))
    return midnight + timedelta(minutes=min(w.at for w in world.waves), hours=-world.policy.freeze_hours)


def start_by(world: World, lever: str) -> datetime:
    """The last moment this kind of change can start and still land before the freeze, on a working day."""
    lv = world.policy.levers[lever]
    return _back(freeze(world), lv.days) - timedelta(hours=lv.hours)


# --- changing a world -----------------------------------------------------------------------------

def _swap(world: World, s: Service) -> World:
    return replace(world, services=tuple(s if x.name == s.name else x for x in world.services))


def _scaled(s: Service) -> Service:
    return replace(s, scaler="HPA") if s.scaler == "none" else s


def apply(world: World, c: Change) -> World:
    if c.kind == "quota":
        return replace(world, cluster=replace(world.cluster, quota=c.after))
    if c.kind == "node-max":
        return replace(world, cluster=replace(world.cluster, node_max=c.after))
    if c.kind == "db-connections":
        return replace(world, databases=tuple(
            replace(d, max_connections=c.after) if d.name == c.target else d for d in world.databases))
    s = world.service(c.target)
    if c.kind == "pool":
        return _swap(world, replace(s, pool=c.after))
    if c.kind == "pause":
        return _swap(world, replace(s, paused=True))
    if c.kind == "max":
        return _swap(world, replace(_scaled(s), max=c.after))
    if c.kind == "cap":
        floors = tuple(replace(f, replicas=min(f.replicas, c.after)) for f in s.floors)
        return _swap(world, replace(_scaled(s), max=c.after, min=min(s.min, c.after), floors=floors))
    if c.kind == "prewarm":
        s = _scaled(s)
        return _swap(world, replace(s, scaler="KEDA", floors=(*s.floors, replace(c.floor, replicas=min(
            c.floor.replicas, s.max)))))
    raise ValueError(c.kind)


def apply_all(world: World, changes: list[Change]) -> World:
    # A cap comes last: it also trims the floor set before it.
    for c in sorted(changes, key=lambda c: c.kind == "cap"):
        world = apply(world, c)
    return world


def double_everything(world: World) -> World:
    return replace(world, services=tuple(
        replace(s, min=s.min * 2, max=s.max * 2) if s.signal else s for s in world.services))


# --- one service on its own -----------------------------------------------------------------------

@lru_cache(maxsize=4096)
def _alone(s: Service, waves, policy_key, turnout: float):
    policy, day = policy_key
    free = World(day, waves, (replace(s, db=None),), Cluster("", "", 4, 0, 10**6, 10**8), (), policy)
    return simulate(free, turnout)[s.name]


@lru_cache(maxsize=512)
def _bad(world: World, turnout: float) -> dict[str, float]:
    return {n: o.bad_minutes for n, o in simulate(world, turnout, detail=False).services.items()}


class _Planner:
    def __init__(self, world: World, turnout: float, now: datetime, refused: set[str]):
        self.start, self.world, self.now, self.refused = world, world, now, refused
        self.turnout = turnout
        self.sized = round(turnout * (1 + world.policy.headroom), 4)
        self.changes: dict[str, Change] = {}
        self.closed: dict[str, Closed] = {}
        self.until = monotonic() + PATIENCE

    def alone(self, s: Service):
        self.tick()
        return _alone(s, self.world.waves, (self.world.policy, self.world.day), self.sized)

    def tick(self) -> None:
        if monotonic() > self.until:
            raise InputError("workloads.yaml", "too large to plan here: leave out Deployments that the games do not touch")

    def open(self, kind: str, target: str) -> bool:
        cid = f"{kind}:{target}"
        reason = "refused" if cid in self.refused else (
            "late" if self.now > start_by(self.world, LEVER.get(kind, kind)) else None)
        if reason:
            self.closed[cid] = Closed(cid, kind, target, reason)
        return reason is None

    def do(self, kind: str, target: str, before: int, after: int, floor: Floor | None = None) -> None:
        cid = f"{kind}:{target}"
        if cid in self.changes:
            before = self.changes[cid].before
        self.changes[cid] = Change(cid, kind, target, before, after, floor)
        self.world = apply_all(self.start, list(self.changes.values()))

    # Peak use of shared limits, from what each service would run if nothing held it back.
    def replicas(self, world: World) -> dict[str, list[int]]:
        return {s.name: [p.replicas for p in self.alone(s).timeline] for s in world.services}

    def nodes_needed(self, world: World) -> int:
        runs = self.replicas(world)
        cpu = [sum(n * s.cpu for s, n in zip(world.services, row))
               for row in zip(*(runs[s.name] for s in world.services))]
        return up(max(cpu) / world.node_millicores())

    def connections(self, world: World, db: str) -> int:
        runs = self.replicas(world)
        users = [s for s in world.services if s.db == db]
        return max((sum(n * s.pool for s, n in zip(users, row)) for row in zip(*(runs[s.name] for s in users))),
                   default=0)

    def by_importance(self) -> list[Service]:
        return sorted(self.world.services, key=lambda s: (-s.priority, s.name))

    def size(self, name: str, grow: float = 1.0) -> None:
        """Raise the maximum to the peak, then find the smallest scheduled floor that keeps bad minutes in bounds."""
        s = self.world.service(name)
        if not s.signal or s.paused:
            return
        allowed = self.world.allowed(s)
        if grow == 1.0 and self.alone(s).bad_minutes <= allowed:
            return
        load = curve(s.signal, self.world.waves, self.sized)
        peak = up(max(load) / s.per_pod)
        if peak > s.max and self.open("max", name):
            self.do("max", name, s.max, peak)
            s = self.world.service(name)
            if grow == 1.0 and self.alone(s).bad_minutes <= allowed:
                return
        if s.min >= s.max or not self.open("prewarm", name):
            return
        base = replace(_scaled(s), scaler="KEDA", floors=self.start.service(name).floors)
        start, end = self.floor_window(base, load)

        def with_floor(n: int) -> Service:
            return replace(base, floors=(*base.floors, Floor(start, end, n)))

        best = max(allowed, self.alone(with_floor(s.max)).bad_minutes)
        low, high = s.min, s.max
        while low < high:
            mid = (low + high) // 2
            if self.alone(with_floor(mid)).bad_minutes <= best:
                high = mid
            else:
                low = mid + 1
        old = self.changes.get(f"prewarm:{name}")
        n = min(s.max, max(low, up((old.after if old else low) * grow)))
        if n > s.min:
            self.do("prewarm", name, s.min, n, Floor(start, end, n))

    def floor_window(self, s: Service, load) -> tuple[int, int]:
        begin, _ = window(self.world.waves)
        carried = s.min * s.per_pod * min(1.0, s.target / s.burst)
        first = next((i for i, x in enumerate(load) if x > carried), 0)
        last = max((i for i in range(1, len(load)) if load[i] > load[i - 1] + 1e-9), default=0)
        warm = (self.world.policy.node_ready_s + s.ready_s) / 60 + MARGIN
        start = int((begin + first / 4 - warm) // QUARTER * QUARTER)
        return max(begin, start), int(-(-(begin + last / 4 + 5) // QUARTER) * QUARTER)

    def fit_databases(self) -> None:
        for db in self.world.databases:
            def over(name: str = db.name) -> int:
                d = next(d for d in self.world.databases if d.name == name)
                return self.connections(self.world, name) - (d.max_connections - self.world.policy.db_reserved)
            if over() <= 0:
                continue
            users = [s for s in self.world.services if s.db == db.name]
            for s in sorted(users, key=lambda s: -(s.pool - s.pool_needed) * self.alone(s).peak):
                if over() > 0 and s.pool > s.pool_needed and self.open("pool", s.name):
                    self.do("pool", s.name, s.pool, s.pool_needed)
            need = self.connections(self.world, db.name) + self.world.policy.db_reserved
            if over() > 0 and db.ceiling > db.max_connections and self.open("db-connections", db.name):
                self.do("db-connections", db.name, db.max_connections, min(db.ceiling, up(need / 50) * 50))
            if over() > 0:
                self.cap(lambda s, name=db.name: s.db == name)

    def fit_nodes(self) -> None:
        c, p = self.world.cluster, self.world.policy
        need = self.nodes_needed(self.world)
        if need <= self.world.node_limit():
            return
        can_grow = need <= c.node_max or self.open("node-max", c.name)
        can_quota = need * c.node_vcpu + p.vcpu_elsewhere <= c.quota or self.open("quota", "account")
        reach = min(10**6 if can_grow else c.node_max,
                    10**6 if can_quota else max(0, c.quota - p.vcpu_elsewhere) // c.node_vcpu)
        for s in reversed(self.by_importance()):
            if need > reach and self.world.pausable(s) and not s.paused and self.open("pause", s.name):
                self.do("pause", s.name, s.min, 0)
                need = self.nodes_needed(self.world)
        goal = min(need, reach)
        if goal > c.node_max:
            self.do("node-max", c.name, c.node_max, goal)
        if goal * c.node_vcpu + p.vcpu_elsewhere > c.quota:
            self.do("quota", "account", c.quota, up((goal * c.node_vcpu + p.vcpu_elsewhere) / 32) * 32)
        if need > self.world.node_limit():
            self.cap(lambda s: True)

    def cap(self, concerns) -> None:
        """Nothing makes room: hold back the least important services so the more important ones keep theirs."""
        for s in reversed(self.by_importance()):
            def harm_above(n: int, s: Service = s) -> float:
                world = apply(self.world, Change("", "cap", s.name, s.max, n)) if n < s.max else self.world
                return sum(h for p, h in self.harm(world) if p > s.priority)
            if not s.signal or s.paused or not concerns(s) or not harm_above(s.max):
                continue
            least = harm_above(1)
            low, high = 1, s.max
            while low < high:
                mid = (low + high + 1) // 2
                if harm_above(mid) <= least:
                    low = mid
                else:
                    high = mid - 1
            if low < s.max and least < harm_above(s.max) and self.open("cap", s.name):
                self.do("cap", s.name, s.max, low)

    def harm(self, world: World) -> tuple:
        """Bad minutes beyond what may be spent, by importance: on the expected night plus on the one with headroom."""
        self.tick()
        totals: dict[int, float] = {s.priority: 0.0 for s in world.services}
        for turnout in {self.turnout, self.sized}:
            night = _bad(world, turnout)
            for s in world.services:
                totals[s.priority] += max(0.0, night[s.name] - self.start.allowed(s))
        return tuple((p, round(totals[p], 2)) for p in sorted(totals, reverse=True))

    def prune(self) -> None:
        """Drops every change the evening does not need, until nothing more can go."""
        now = self.harm(self.world)
        order = ["cap", "pause", "db-connections", "pool", "quota", "node-max", "prewarm", "max"]
        again = True
        while again:
            again = False
            for c in sorted(self.changes.values(), key=lambda c: order.index(c.kind)):
                world = apply_all(self.start, [x for x in self.changes.values() if x.id != c.id])
                harm = self.harm(world)
                if harm <= now:
                    del self.changes[c.id]
                    self.world, now, again = world, harm, True

    def explain(self) -> None:
        done, expected = (simulate(self.world, t, detail=False) for t in (self.sized, self.turnout))
        for c in self.changes.values():
            world = apply_all(self.start, [x for x in self.changes.values() if x.id != c.id])
            self.tick()
            c.if_skipped = worst_change(world, done, simulate(world, self.sized, detail=False))
            c.if_skipped_expected = worst_change(world, expected, simulate(world, self.turnout, detail=False))

    def run(self) -> Plan:
        for s in self.by_importance():
            self.size(s.name)
        self.fit_databases()
        self.fit_nodes()
        # Alone, each service gets its nodes at once. Together they queue, so check and widen where needed.
        for _ in range(4):
            night = simulate(self.world, self.sized, detail=False)
            slow = [s.name for s in self.by_importance() if f"cap:{s.name}" not in self.changes
                    and night[s.name].cause == "slow" and night[s.name].bad_minutes > self.world.allowed(s)
                    and max((f.replicas for f in s.floors), default=s.min) < s.max]
            if not slow:
                break
            for name in slow:
                self.size(name, grow=1.1)
            self.fit_databases()
            self.fit_nodes()
        self.prune()
        self.explain()
        kept = [c for c in self.closed.values() if c.id not in self.changes]
        return Plan(self.world, sorted(self.changes.values(), key=lambda c: (start_by(self.start, c.lever), c.id)), kept)


def worst_change(world: World, done: Night, without: Night) -> dict:
    s = max(world.services, key=lambda s: (without[s.name].bad_minutes - done[s.name].bad_minutes, s.priority))
    return {"service": s.name, "bad": round(without[s.name].bad_minutes - done[s.name].bad_minutes, 1)}


def make_plan(world: World, turnout: float = 1.0, day: int = 0, refused: set[str] | None = None) -> Plan:
    return _Planner(world, turnout, decision_days(world)[day], refused or set()).run()


def status(world: World, night: Night, s: Service) -> str:
    bad = night[s.name].bad_minutes
    return "holds" if bad == 0 else "spends" if bad <= s.budget_left else "breaks"


def holds_up_to(world: World) -> int:
    """The highest turnout, in steps of 5%, at which no service goes past the error budget it has left.
    The search stops at MOST."""
    def ok(percent: int) -> bool:
        night = simulate(world, percent / 100, detail=False)
        return all(status(world, night, s) != "breaks" for s in world.services)
    low, high = 0, MOST // 5
    while low < high:
        mid = (low + high + 1) // 2
        if ok(mid * 5):
            low = mid
        else:
            high = mid - 1
    return low * 5
