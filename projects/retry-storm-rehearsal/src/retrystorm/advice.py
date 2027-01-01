"""Turns replays into answers: does it come back, what ends it now, what stops it next time."""

import math
from dataclasses import dataclass, field, replace

from . import manifests as m
from .engine import WARMUP, Rehearsal, calls_per_request, run
from .model import Action, Outcome, Trigger

AFTER = 180.0
MINUTES_A_MONTH = 30 * 24 * 60
HOLDS = (20, 30, 60, 120)
SHARES = [n / 100 for n in range(10, 101, 5)]
COUNTED = 180.0


@dataclass
class Look:
    reading: m.Reading
    calls_on_paper: int
    calls_per_request: int
    capacity: float
    safe_rate: float
    outcome: Outcome
    minutes_to_empty: float
    budget_used: float


@dataclass
class Way:
    key: str
    recovered: bool
    recovery_s: float | None
    lost: float
    counted_s: float
    outcome: Outcome
    share: float | None = None
    seconds: float | None = None
    pods: int | None = None
    patch: str | None = None


@dataclass
class Window:
    """How many calls may be in flight: enough to carry the load, few enough to answer before the try times out."""

    floor: int
    ceiling: int
    timeout: float
    capacity: float
    connections: int | None = None
    pending: int | None = None


@dataclass
class Fix:
    key: str
    recovered: bool = False
    recovery_s: float | None = None
    lost: float = 0.0
    calls_per_request: int = 0
    manifests: str | None = None
    pods: int | None = None
    cost: float = 0.0
    per_proxy: dict = field(default_factory=dict)
    window: Window | None = None
    recommended: bool = False
    outcome: Outcome | None = None
    why_not: str | None = None


def rehearse(text: str, facts: m.Facts, trigger: Trigger, slo: float = 99.9) -> Look:
    got = m.parse(text, facts)
    system = got.system
    calls = calls_per_request(system)
    paper = system.client.tries * math.prod(h.tries for h in system.hops)
    out = run(system, trigger, after=AFTER)
    allowed = (100 - slo) / 100
    budget = system.rate * MINUTES_A_MONTH * 60 * allowed
    capacity = system.pool.capacity
    return Look(got, paper, calls, capacity, capacity / calls, out, MINUTES_A_MONTH * allowed, out.bad / budget)


def tipping_point(text: str, facts: m.Facts, trigger: Trigger) -> int | None:
    """The shortest trigger, in whole seconds, that the system does not come back from. None if this one is not enough."""
    system = m.parse(text, facts).system

    def stuck(seconds):
        return not run(system, replace(trigger, seconds=seconds), after=AFTER).recovered

    low, high = 0, math.ceil(trigger.seconds)
    if not stuck(high):
        return None
    while high - low > 1:
        mid = (low + high) // 2
        if stuck(mid):
            high = mid
        else:
            low = mid
    return high


# --- during the incident -------------------------------------------------------------------------


def _way(key: str, at: Rehearsal, action: Action, **extra) -> Way:
    out = at.then(action, COUNTED)
    lost = sum(b.bad for b in out.buckets if b.start >= at.acted)
    recovery = None if out.recovery_s is None else max(0.0, out.trigger_end + out.recovery_s - at.acted)
    counted = out.buckets[-1].start + 5 - math.ceil(at.acted / 5) * 5
    return Way(key, out.recovered, recovery, lost, counted, out, **extra)


def _shed(at: Rehearsal, share: float, seconds: float) -> Way:
    share = round(share, 2)
    return _way("shed", at, Action("shed", share=share, seconds=seconds), share=share, seconds=seconds)


def try_shed(text, facts, trigger, act_after, share, seconds) -> Way:
    return _shed(Rehearsal(m.parse(text, facts).system, trigger, act_after), share, seconds)


def _smallest_shed(at: Rehearsal) -> Way | None:
    """The shed that loses the fewest requests, among the smallest share that works for each length."""
    best = None
    rate, tries = at.system.rate, at.system.client.tries
    for hold in HOLDS:
        # A request is lost for certain when each of its tries is turned away: no use in replaying a worse cut.
        open_ = [s for s in SHARES if best is None or s**tries * hold * rate < best.lost]
        if not open_ or not _shed(at, open_[-1], hold).recovered:
            continue
        low, high, found = 0, len(open_) - 1, None
        while low <= high:
            mid = (low + high) // 2
            way = _shed(at, open_[mid], hold)
            if way.recovered:
                found, high = way, mid - 1
            else:
                low = mid + 1
        if found and (best is None or found.lost < best.lost):
            best = found
    return best


def ways_out(text: str, facts: m.Facts, trigger: Trigger, act_after: float) -> list[Way]:
    got = m.parse(text, facts)
    at = Rehearsal(got.system, trigger, act_after)
    pods = got.max_pods if got.max_pods and got.max_pods > got.system.pool.pods else got.system.pool.pods * 2
    ways = [
        _way("wait", at, Action("wait")),
        _way("roll", at, Action("roll", ready_s=got.ready_s)),
        _way("restart", at, Action("restart", ready_s=got.ready_s)),
        _way("scale", at, Action("scale", pods=pods, ready_s=got.ready_s), pods=pods),
    ]
    shed = _smallest_shed(at) or _shed(at, SHARES[-1], HOLDS[-1])
    if got.edge_route:
        shed.patch = m.shed_patch(text, got, shed.share)
    return [*ways, shed]


# --- after the incident --------------------------------------------------------------------------


def _capacity_during(got: m.Reading, trigger: Trigger) -> float:
    pool = got.system.pool
    if trigger.kind == "slow":
        return pool.capacity / trigger.factor
    if trigger.kind == "pods":
        return pool.capacity * max(0, pool.pods - int(trigger.factor)) / pool.pods
    return pool.capacity


def cap_window(got: m.Reading, trigger: Trigger) -> Window:
    pool, last = got.system.pool, got.system.hops[-1]
    patience = min(t for t in (last.per_try, last.timeout, got.system.client.timeout) if t)
    worst = _capacity_during(got, trigger) or pool.capacity
    floor = math.ceil(round(got.system.rate * pool.service_s * 1.2, 6))
    ceiling = math.floor(round(worst * patience, 6))
    w = Window(floor, ceiling, patience, worst)
    total = math.floor(ceiling * 0.8)
    connections = max(1, min(2 * pool.slots, total) // got.callers)
    if connections * got.callers >= floor:
        w.connections = connections
        w.pending = max(1, (total - connections * got.callers) // got.callers)
    return w


def _try_fix(key: str, text: str, facts: m.Facts, trigger: Trigger, **extra) -> Fix:
    system = m.parse(text, facts).system
    out = run(system, trigger, after=AFTER)
    lost = sum(b.bad for b in out.buckets if b.start >= WARMUP)
    return Fix(key, out.recovered, out.recovery_s, lost, calls_per_request(system), text, outcome=out, **extra)


def _enough_pods(text, got, facts, trigger, pod_cost) -> Fix:
    pool = got.system.pool
    # Enough to keep up even while it fails. If that is not enough, enough for every retry.
    load = got.system.rate * pool.service_s / pool.slots_per_pod
    calm = math.ceil(load + trigger.factor if trigger.kind == "pods" else load * trigger.factor)
    need = math.ceil(load * calls_per_request(got.system))
    if min(calm, need) > 5000:
        return Fix("pods", why_not=f"It would take {min(calm, need)} pods.")

    def attempt(n):
        cost = (n - pool.pods) * pod_cost
        return _try_fix("pods", m.set_pods(text, got, n), facts, trigger, pods=n, cost=cost)

    low, high = pool.pods, max(min(calm, need), pool.pods + 1)
    best = attempt(high)
    while not best.recovered and high < min(5000, max(calm, need) * 1.5):
        low, high = high, min(5000, math.ceil(high * 1.25))
        best = attempt(high)
    while best.recovered and high - low > max(1, high // 20):
        mid = (low + high) // 2
        way = attempt(mid)
        if way.recovered:
            best, high = way, mid
        else:
            low = mid
    return best


def fixes(text: str, facts: m.Facts, trigger: Trigger, pod_cost: float = 0.0) -> list[Fix]:
    got = m.parse(text, facts)
    hops = got.system.hops
    found = []

    window = cap_window(got, trigger)
    if window.connections:
        capped = m.cap_waiting(text, got, window.connections, window.pending)
        found.append(_try_fix("cap", capped, facts, trigger, window=window))
        found[-1].per_proxy = {"maxConnections": window.connections, "http1MaxPendingRequests": window.pending}
    else:
        why = (
            f"The load needs {window.floor} calls in flight and only {window.ceiling} can be answered "
            f"within {window.timeout:g} s while the failure lasts."
        )
        found.append(Fix("cap", window=window, why_not=why))

    outer = [i for i, h in enumerate(hops[:-1]) if h.tries > 1 and got.hop_routes[i]]
    if outer:
        quiet = text
        for i in outer:
            quiet = m.set_attempts(quiet, got, i, 0)
        found.append(_try_fix("edge", quiet, facts, trigger))
    if hops[-1].tries > 1 and got.hop_routes[-1]:
        one = max(1, round(got.system.rate * got.system.pool.service_s * 0.2 / got.callers))
        found.append(_try_fix("budget", m.cap_retries(text, got, one), facts, trigger, per_proxy={"maxRetries": one}))
    found.append(_enough_pods(text, got, facts, trigger, pod_cost))

    now = _try_fix("now", text, facts, trigger)
    working = [f for f in found if f.recovered and (not now.recovered or f.lost < now.lost * 0.8 - 1)]
    if working:
        min(working, key=lambda f: (f.cost, f.lost)).recommended = True
    return found


def holds_to(text: str, facts: m.Facts, trigger: Trigger) -> float | None:
    """The highest traffic up to three times today's, in steps of 10 %, at which it still comes back."""

    def holds(n):
        system = m.parse(text, replace(facts, rate=facts.rate * (1 + n / 10))).system
        return run(system, trigger, after=AFTER).recovered

    low, high = 0, 20
    if not holds(0):
        return None
    if holds(high):
        return facts.rate * 3
    while high - low > 1:
        mid = (low + high) // 2
        if holds(mid):
            low = mid
        else:
            high = mid
    return facts.rate * (1 + low / 10)
