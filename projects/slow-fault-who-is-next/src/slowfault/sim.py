"""A made-up cloud: traffic by hour and weekday, growth, limits, drops. Nothing here is read by the finder."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import numpy as np

from .model import KEYS, LIST, Observed, Ticket, iso

NOW = datetime(2026, 12, 28, 7, 0, tzinfo=UTC)
HISTORY_DAYS = 42
AHEAD_DAYS = 28
START = NOW - timedelta(days=HISTORY_DAYS)
NOW_HOUR = HISTORY_DAYS * 24
HOURS = (HISTORY_DAYS + AHEAD_DAYS) * 24

LIST_LIMIT = 262_144
HOLD_SECONDS = 120.0
LEAK_SHARE = 0.0004  # one finished connection in 2,500 is never cleared away
RAISE_STEP = 0.06


def at(hour: float) -> datetime:
    return START + timedelta(hours=float(hour))


def hour_of(moment: datetime) -> int:
    return round((moment - START) / timedelta(hours=1))


@dataclass
class Host:
    key: str
    name: str
    peak: int  # UTC hour of the busiest traffic
    weekend: float
    growth: float  # per week
    day_noise: float
    rate: float = 500.0  # new connections a second at the busiest hour
    sensitive: str = "payments"


@dataclass(frozen=True)
class Effect:
    """What a change really does on the hosts that got it."""

    change: str
    measure: str
    kind: str  # "leak": fills by traffic from then on; "jump": steps up at once
    size: float = 0.0  # leak: percent of limit per new connection; jump: points of the limit
    per_host: tuple[tuple[str, float], ...] = ()  # workloads differ, so a jump can too


@dataclass
class Rollout:
    change: str
    title: str
    by: str
    when: dict[str, int]  # customer -> hour


@dataclass
class Scenario:
    seed: int
    hosts: list[Host]
    rollouts: list[Rollout]
    effects: list[Effect]
    # per customer, effects caused by its own change alone
    own_effects: dict[str, list[Effect]] = field(default_factory=dict)
    ticket_texts: dict[str, tuple[str, str]] = field(default_factory=dict)
    failing: list[str] = field(default_factory=list)  # customers whose failures this week are reported
    # failures with no measurement behind them (an expired certificate): customer -> hour
    silent: dict[str, int] = field(default_factory=dict)
    detect_minutes: dict[str, int] = field(default_factory=dict)
    resolve_hours: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Action:
    customer: str
    hour: int
    kind: str  # "move": to a repaired server, cuts open connections once; "raise": raise the list limit
    broken: bool = False  # a prepared fault for tests: the new server was never repaired


@dataclass
class World:
    scenario: Scenario
    values: np.ndarray  # [customer, measure, hour], history and future
    raw: np.ndarray  # same, before the cap at 100 percent
    fail_hours: dict[str, list[int]]


def _rng(seed: int, *parts: int) -> np.random.Generator:
    return np.random.default_rng([seed, *parts])


def traffic(s: Scenario, i: int) -> np.ndarray:
    """New connections a second, hour by hour. Does not depend on any repair."""
    h = s.hosts[i]
    rng = _rng(s.seed, 1, i)
    t = np.arange(HOURS)
    clock = (START.hour + t) % 24
    shape = 0.25 + 0.75 * (0.5 + 0.5 * np.cos(2 * np.pi * (clock - h.peak) / 24)) ** 2
    weekday = (START.weekday() + (START.hour + t) // 24) % 7
    week = np.where(weekday >= 5, h.weekend, 1.0)
    grow = (1 + h.growth) ** ((t - NOW_HOUR) / 168)
    days = np.repeat(rng.lognormal(0, h.day_noise, HOURS // 24 + 2), 24)[:HOURS]
    return h.rate * shape * week * grow * days * rng.lognormal(0, 0.03, HOURS)


def _base(s: Scenario, i: int, r: np.ndarray) -> np.ndarray:
    """Healthy values of the twelve measures for host i."""
    rng = _rng(s.seed, 2, i)
    load = r / s.hosts[i].rate
    t = np.arange(HOURS)

    def n(sd: float) -> np.ndarray:
        return rng.normal(0, sd, HOURS)

    out = {
        "cpu": 8 + rng.uniform(25, 45) * load + n(1.5),
        "memory": rng.uniform(40, 62) + 6 * load + n(0.5),
        "swap": rng.uniform(1, 5) + n(0.3),
        "disk": rng.uniform(30, 58) + t * rng.uniform(0.001, 0.006) + n(0.2),
        LIST: 100 * HOLD_SECONDS * r / LIST_LIMIT + n(0.25),
        "open_files": rng.uniform(15, 30) + 12 * load + n(0.6),
        "processes": rng.uniform(12, 25) + 4 * load + n(0.4),
        "disk_wait": rng.uniform(2, 6) + 2 * load + n(0.4),
        "net_in": r * rng.uniform(0.5, 0.9) + n(8),
        "net_out": r * rng.uniform(0.9, 1.6) + n(12),
        "new_connections": r + n(2),
        "resends": rng.uniform(0.1, 0.5) + n(0.03),
    }
    return np.clip(np.stack([out[k] for k in KEYS]), 0, None)


def simulate(s: Scenario, actions: tuple[Action, ...] = ()) -> World:
    n = len(s.hosts)
    values = np.zeros((n, len(KEYS), HOURS))
    raw = np.zeros_like(values)
    fail_hours: dict[str, list[int]] = {}
    effects = {e.change: [x for x in s.effects if x.change == e.change] for e in s.effects}
    t = np.arange(HOURS)
    for i, host in enumerate(s.hosts):
        r = traffic(s, i)
        v = _base(s, i, r)
        flow = r * 3600.0
        got: list[tuple[int, Effect]] = []
        for ro in s.rollouts:
            if host.key in ro.when:
                got += [(ro.when[host.key], e) for e in effects.get(ro.change, [])]
        for e in s.own_effects.get(host.key, []):
            own = next(ro for ro in s.rollouts if ro.change == e.change)
            got.append((own.when[host.key], e))
        moves = sorted(a.hour for a in actions if a.customer == host.key and a.kind == "move" and not a.broken)
        broken = sorted(a.hour for a in actions if a.customer == host.key and a.kind == "move" and a.broken)
        raises = [a.hour for a in actions if a.customer == host.key and a.kind == "raise"]
        room = np.ones(HOURS)
        for hour in raises:
            room[t >= hour] = 1 + RAISE_STEP

        def build(moved: list[int], v=v, got=got, flow=flow, key=host.key) -> np.ndarray:
            out = v.copy()
            for start, e in got:
                m = KEYS.index(e.measure)
                on = t >= start
                if e.kind == "jump":
                    add = np.where(on, dict(e.per_host).get(key, e.size), 0.0)
                else:
                    add = np.cumsum(np.where(on, flow * e.size, 0.0))
                for hour in moved:  # the repaired server does not have the change
                    add = np.where(t >= hour, 0.0, add)
                out[m] = out[m] + add
            return out

        # After a failure this week, support moves the customer to a spare server without the change.
        full = build(moves)
        if host.key in s.failing and host.key not in s.silent:
            first = _first_over(full, room, 0)
            if first is not None and first < NOW_HOUR:
                moves = sorted([*moves, first + s.resolve_hours.get(host.key, 4)])
                full = build(moves)
        for hour in broken:
            full[KEYS.index(LIST), hour] = min(full[KEYS.index(LIST), hour], 30)
        for hour in moves + broken:  # open connections are cut once
            if hour < HOURS:
                full[KEYS.index(LIST), hour] *= 0.15
        limited = [k for k, key in enumerate(KEYS) if k < 7]
        full[limited] = full[limited] / room
        raw[i] = full
        values[i] = full
        values[i, limited] = np.minimum(full[limited], 100.0)
        over = np.flatnonzero((full[limited] >= 100).any(axis=0))
        fail_hours[host.key] = [int(h) for j, h in enumerate(over) if j == 0 or h > over[j - 1] + 24]
    return World(s, values, raw, fail_hours)


def _first_over(full: np.ndarray, room: np.ndarray, start: int) -> int | None:
    over = np.flatnonzero((full[:7] / room >= 100).any(axis=0)[start:])
    return int(over[0]) + start if over.size else None


def solve_rate(s: Scenario, key: str, change_hour: int, fail_hour: int) -> float:
    """Traffic that makes this host's list full first at about fail_hour with the shared leak."""
    i = next(j for j, h in enumerate(s.hosts) if h.key == key)
    s.hosts[i].rate = 1.0
    r = traffic(s, i)
    leak = np.cumsum(np.where(np.arange(HOURS) >= change_hour, 100 * LEAK_SHARE * r * 3600 / LIST_LIMIT, 0.0))
    per_rate = 100 * HOLD_SECONDS * r / LIST_LIMIT + leak
    return float(100.0 / per_rate[: fail_hour + 1].max())


def observe(world: World) -> Observed:
    s = world.scenario
    events = []
    for ro in s.rollouts:
        for customer, hour in ro.when.items():
            if NOW_HOUR - 30 * 24 <= hour < NOW_HOUR:
                events.append({
                    "specversion": "1.0",
                    "id": f"{ro.change}.{customer}",
                    "source": "/made-up-cloud/changes",
                    "type": "example.cloud.change.applied",
                    "subject": customer,
                    "time": iso(at(hour)),
                    "data": {"change": ro.change, "title": ro.title, "by": ro.by},
                })
    events.sort(key=lambda e: (e["time"], e["id"]))
    tickets = []
    for key in s.failing:
        fails = [h for h in world.fail_hours[key] if h < NOW_HOUR]
        hour = s.silent.get(key, fails[0] if fails else None)
        if hour is None:
            continue
        what, text = s.ticket_texts[key]
        tickets.append(Ticket(key, at(hour) + timedelta(minutes=s.detect_minutes.get(key, 30)), what, text))
    tickets.sort(key=lambda k: (k.opened, k.customer))
    return Observed(START, NOW, [h.key for h in s.hosts], {h.key: h.name for h in s.hosts}, tickets, events,
                    world.values[:, :, :NOW_HOUR].copy(), LIST_LIMIT)
