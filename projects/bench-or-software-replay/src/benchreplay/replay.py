"""Cause by taking away: play the same build again and change one thing at a time.

Input is the bytes of a recording and nothing else. The answer follows from four plays:
as recorded, with the bench back within its limits, all 100 moments, and the last
released build at all 100 moments.
"""

from dataclasses import dataclass, field

from . import engine
from . import recording as rec

MATCH_US = 200
PROMISE_MESSAGE_US = 700
PROMISE_CLOCK_US = 100
PROMISE_POWER_US = 200
MOST = engine.MOMENTS // 2


@dataclass(frozen=True)
class OutOfLimit:
    part: str
    bench_no: int
    measured: str
    promised: str


@dataclass(frozen=True)
class Gap:
    source: str
    first: int
    last: int
    how_many: int


@dataclass(frozen=True)
class Measured:
    wait_us: int
    two_us: int

    @property
    def red(self) -> bool:
        return self.wait_us > engine.LIMIT_US or self.two_us > 0


@dataclass
class Verdict:
    answer: str  # bench | every | some | both | cannot
    build: str
    released: str
    bench_no: int
    cut_us: int
    recorded: Measured
    as_recorded: engine.Play | None = None
    within_limits: engine.Play | None = None
    red: list = field(default_factory=list)
    released_red: list = field(default_factory=list)
    out_of_limits: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    worst_message_us: int = 0
    clock_us: int = 0
    power_lag_us: int = 0

    @property
    def moment(self) -> int:
        return self.cut_us % engine.CYCLE_US // engine.MOMENT_US


def _ms(us: int) -> str:
    return f"{us / 1000:.2f} ms"


def _version(code: int) -> str:
    return f"{code // 10}.{code % 10}"


def check(raw: bytes) -> Verdict:
    records = rec.read(raw)
    by = {apid: [r for r in records if r.apid == apid] for apid in rec.SOURCES}
    log = {}
    for r in by[rec.BENCH]:
        log.setdefault(r.kind, []).append(r)
    one = lambda kind: log[kind][0]
    build, released = _version(one(rec.RUN_BUILD).value), _version(one(rec.RUN_RELEASED).value)
    bench_no, cut = one(rec.RUN_BENCH_NO).value, one(rec.CUT_LOGGED).time_us
    power_lag = one(rec.POWER_GONE).time_us - cut
    line_open = one(rec.LINE_OPEN).time_us
    checks = sorted(r.value for r in log[rec.CLOCK_CHECK])
    clock = checks[len(checks) // 2]
    end = one(rec.SPAN_END).time_us
    valve = [(r.time_us, chr(r.kind), r.value) for r in by[rec.VALVE]]
    wait, _, _, two = engine.measure(valve, end)

    verdict = Verdict("cannot", build, released, bench_no, cut, Measured(wait, two))
    verdict.clock_us, verdict.power_lag_us = clock, power_lag
    verdict.red, verdict.released_red = engine.red_moments(build), engine.red_moments(released)
    verdict.gaps = [Gap(rec.SOURCES[a], *g) for a, gaps in rec.missing(records).items() for g in gaps]
    # A lost record looks exactly like a silent computer, so nothing is concluded from it.
    if verdict.gaps:
        return verdict

    heard = {r.value: r.time_us - clock for r in by[rec.B_HEARD]}
    at_valve = {(chr(r.kind), r.value): r.time_us for r in by[rec.VALVE]}
    delay_ab, delay_av, delay_bv = {}, {}, {}
    for r in by[rec.A_SENDS]:
        if r.kind & engine.SOL and r.time_us < line_open:
            delay_ab[r.time_us] = heard[r.time_us] - r.time_us if r.time_us in heard else None
        if r.kind & engine.CMD:
            seen = at_valve.get(("A", r.time_us))
            delay_av[r.time_us] = None if seen is None else seen - r.time_us
    for r in by[rec.B_SENDS]:
        sent = round((r.time_us - clock) / engine.MOMENT_US) * engine.MOMENT_US
        seen = at_valve.get(("B", r.time_us))
        delay_bv[sent] = None if seen is None else seen - r.time_us

    as_recorded = engine.play(build, engine.Bench(cut, power_lag, line_open, clock, delay_ab, delay_av, delay_bv))
    verdict.as_recorded = as_recorded

    delays = [d for table in (delay_ab, delay_av, delay_bv) for d in table.values()]
    verdict.worst_message_us = max((d for d in delays if d is not None), default=0)
    lost = delays.count(None)
    found = []
    for name, table in (("from A to B", delay_ab), ("from A to the valve", delay_av), ("from B to the valve", delay_bv)):
        worst = max((d for d in table.values() if d is not None), default=0)
        if worst > PROMISE_MESSAGE_US:
            found.append(("network switch", f"a message {name} took {_ms(worst)}", "at most 0.70 ms"))
    if lost:
        found.append(("network switch", f"{lost} messages never arrived", "every message arrives"))
    if abs(clock) > PROMISE_CLOCK_US:
        found.append(("time card", f"the clock that stamps B ran {_ms(clock)} off", "within 0.10 ms"))
    if power_lag > PROMISE_POWER_US:
        found.append(("power switch", f"A kept its power {_ms(power_lag)} after the cut was logged", "at most 0.20 ms"))
    verdict.out_of_limits = [OutOfLimit(part, bench_no, m, p) for part, m, p in found]

    same = abs(as_recorded.wait_us - wait) <= MATCH_US and abs(as_recorded.two_us - two) <= MATCH_US
    if not (as_recorded.red and same):
        return verdict

    def kept(table):
        return {t: d for t, d in table.items() if d is not None and d <= PROMISE_MESSAGE_US}

    within = engine.play(
        build,
        engine.Bench(
            cut,
            power_lag if power_lag <= PROMISE_POWER_US else 0,
            cut,
            clock if abs(clock) <= PROMISE_CLOCK_US else 0,
            kept(delay_ab),
            kept(delay_av),
            kept(delay_bv),
        ),
    )
    verdict.within_limits = within
    if not within.red:
        verdict.answer = "both" if verdict.red else "bench"
    elif verdict.red:
        verdict.answer = "every" if len(verdict.red) > MOST else "some"
    return verdict
