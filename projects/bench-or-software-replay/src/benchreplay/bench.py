"""The stand-in for the real bench: plays a test with whatever faults it is given and writes
down what a bench would record. There is no hardware behind it.

The checker never imports this file.
"""

import random
from dataclasses import dataclass, field

from . import engine
from . import recording as rec

# Which log entries a recorder fault swallows: (source, cycle relative to the cut).
ALL_LOGS = (rec.A_SENDS, rec.B_HEARD, rec.VALVE)


@dataclass
class Fault:
    """What is wrong with the bench in one run. The defaults are a healthy bench."""

    slow_ab_us: int = 0  # every sign of life takes this long to reach B
    slow_av_us: int = 0  # every command of A takes this long to reach the valve
    slow_bv_us: int = 0  # every command of B takes this long to reach the valve
    power_lag_us: int = 0  # the switch sticks; A's line to B still opens on time
    b_clock_us: int = 0  # the clock that stamps everything about B runs ahead
    lost: tuple = ()  # (apid, first cycle, last cycle) relative to the cut's cycle
    unlogged_late_b_us: int = 0  # B starts late once and no log says why


@dataclass
class Setup:
    build: str
    released: str
    bench_no: int
    cut_in_cycle_us: int
    fault: Fault = field(default_factory=Fault)
    seed: int = 0
    first_count: int = 100


def record(setup: Setup) -> bytes:
    rnd, f = random.Random(setup.seed), setup.fault
    cut = engine.CUT_CYCLE * engine.CYCLE_US + setup.cut_in_cycle_us

    def wire(slow):
        # Ordinary scatter, well inside the promise of 0.7 ms.
        return slow or engine.MESSAGE_US + rnd.randint(-8, 8)

    plan = engine.sends(setup.build)
    times = [c * engine.CYCLE_US + at for c in range(engine.CYCLES) for at, _ in plan]
    later = [c * engine.CYCLE_US + at for c in range(engine.CYCLES) for at in (5300, 5500)]
    bench = engine.Bench(
        cut_us=cut,
        power_lag_us=f.power_lag_us or rnd.randint(0, 40),
        line_open_us=cut,
        b_clock_us=f.b_clock_us,
        delay_ab={t: wire(f.slow_ab_us) for t in times},
        delay_av={t: wire(f.slow_av_us) for t in times},
        delay_bv={t: wire(f.slow_bv_us) for t in later},
    )
    played = engine.play(setup.build, bench)
    if f.unlogged_late_b_us:
        late = f.unlogged_late_b_us
        played.b_sends = [t + late for t in played.b_sends]
        played.valve = sorted((s + late if w == "B" else s, w, t + late if w == "B" else t) for s, w, t in played.valve)

    rows = []  # (true time, order, apid, stamp, kind, value)
    add = lambda true, apid, stamp, kind, value: rows.append((true, len(rows), apid, stamp, kind, value))
    for kind, value in (
        (rec.RUN_BUILD, _code(setup.build)),
        (rec.RUN_RELEASED, _code(setup.released)),
        (rec.RUN_BENCH_NO, setup.bench_no),
    ):
        add(0, rec.BENCH, 0, kind, value)
    for c in range(1, engine.CYCLES, 3):
        add(c * engine.CYCLE_US, rec.BENCH, c * engine.CYCLE_US, rec.CLOCK_CHECK, f.b_clock_us + rnd.randint(-15, 15))
    add(cut, rec.BENCH, cut, rec.CUT_LOGGED, 0)
    add(cut, rec.BENCH, cut, rec.LINE_OPEN, 0)
    add(cut + bench.power_lag_us, rec.BENCH, cut + bench.power_lag_us, rec.POWER_GONE, 0)
    end = engine.CYCLES * engine.CYCLE_US
    add(end, rec.BENCH, end, rec.SPAN_END, 0)
    for t, kind in played.a_sends:
        add(t, rec.A_SENDS, t, kind, 0)
    for sent, arrived in played.heard:
        add(arrived, rec.B_HEARD, arrived + f.b_clock_us, engine.SOL, sent)
    for t in played.b_sends:
        add(t, rec.B_SENDS, t + f.b_clock_us, engine.CMD, 0)
    for stamp, who, sent in played.valve:
        # The valve log names the command by the time its sender gave it.
        add(stamp - (f.b_clock_us if who == "B" else 0), rec.VALVE, stamp, ord(who), sent + (f.b_clock_us if who == "B" else 0))

    counts, out = {}, []
    for true, _, apid, stamp, kind, value in sorted(rows):
        count = counts.get(apid, setup.first_count)
        counts[apid] = (count + 1) % rec.WRAP
        cycle = true // engine.CYCLE_US - engine.CUT_CYCLE
        if any(apid == a and lo <= cycle <= hi for a, lo, hi in f.lost):
            continue
        out.append(rec.pack(rec.Record(apid, count, stamp, kind, value)))
    return b"".join(out)


def _code(build: str) -> int:
    major, minor = build.split(".")
    return int(major) * 10 + int(minor)
