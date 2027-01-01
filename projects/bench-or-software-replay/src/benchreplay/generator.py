"""Makes red runs whose true cause is known, because this program put it there.

It is a separate program from the checker. Run `python -m benchreplay.generator OUT` to get
one .bin per run and truth.json beside them; the checker reads only the .bin files.
All mixes and fault sizes are made up.
"""

import json
import random
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from . import bench, engine
from . import recording as rec

# What each build does wrong, known here by construction: the moments at which it is red by itself.
OWN_FAULT = {"4.1": range(0), "4.2": range(11, 17), "4.3": range(100), "3.8": range(11, 17)}
RELEASED = {"4.1": "4.1", "4.2": "4.1", "4.3": "4.1", "3.8": "3.7"}
MIX = (
    ("software", 60),
    ("every", 30),
    ("software, bench also out", 20),
    ("bench", 60),
    ("both", 30),
    ("recorder", 20),
    ("software, recorder lost", 10),
    ("unlogged", 10),
)


@dataclass
class Made:
    setup: bench.Setup
    raw: bytes
    truth: str  # some | every | bench | both | recorder
    persists: bool  # the bench fault is still there when the test is run again


def measured(raw: bytes) -> tuple[int, int]:
    records = rec.read(raw)
    end = next(r.time_us for r in records if r.apid == rec.BENCH and r.kind == rec.SPAN_END)
    wait, _, _, two = engine.measure([(r.time_us, chr(r.kind)) for r in records if r.apid == rec.VALVE], end)
    return wait, two


def is_red(raw: bytes) -> bool:
    wait, two = measured(raw)
    return wait > engine.LIMIT_US or two > 0


def _bench_fault(rnd) -> tuple[bench.Fault, range]:
    return rnd.choice(
        (
            (bench.Fault(slow_ab_us=rnd.randrange(4100, 9000)), range(100)),
            (bench.Fault(slow_bv_us=rnd.randrange(6200, 12000)), range(100)),
            (bench.Fault(b_clock_us=rnd.randrange(6500, 12000)), range(100)),
            (bench.Fault(power_lag_us=rnd.randrange(34000, 40000)), range(75, 100)),
        )
    )


def _lost() -> bench.Fault:
    return bench.Fault(lost=tuple((apid, -1, 0) for apid in bench.ALL_LOGS))


def _one(kind: str, rnd) -> tuple[str, int, bench.Fault, str]:
    """(build, moment, fault, true cause) for one attempt."""
    build = rnd.choice(("4.2", "4.2", "3.8"))
    inside = rnd.choice(OWN_FAULT["4.2"])
    outside = rnd.choice([m for m in range(100) if m not in OWN_FAULT["4.2"]])
    if kind == "software":
        return build, inside, bench.Fault(), "some"
    if kind == "every":
        return "4.3", rnd.randrange(100), bench.Fault(), "every"
    if kind == "software, bench also out":
        fault = rnd.choice(
            (
                bench.Fault(slow_bv_us=rnd.randrange(800, 2000)),
                bench.Fault(slow_ab_us=rnd.randrange(800, 3000)),
                bench.Fault(b_clock_us=rnd.choice((-1, 1)) * rnd.randrange(200, 1500)),
            )
        )
        return build, inside, fault, "some"
    if kind in ("bench", "both"):
        fault, moments = _bench_fault(rnd)
        if kind == "bench":
            return "4.1", rnd.choice(moments), fault, "bench"
        return build, rnd.choice([m for m in moments if m not in OWN_FAULT["4.2"]]), fault, "both"
    if kind == "recorder":
        return "4.1", outside, _lost(), "recorder"
    if kind == "software, recorder lost":
        return build, inside, _lost(), "some"
    late = rnd.randrange(6000, 12000)
    return "4.1", rnd.randrange(100), bench.Fault(unlogged_late_b_us=late), "bench"


def make_one(kind: str, rnd, bench_no: int | None = None, fault=None) -> Made:
    for _ in range(200):
        build, moment, drawn, truth = _one(kind, rnd)
        setup = bench.Setup(
            build,
            RELEASED[build],
            bench_no or rnd.choice((1, 2, 3)),
            moment * engine.MOMENT_US,
            fault or drawn,
            seed=rnd.randrange(1 << 30),
            first_count=rnd.randrange(rec.WRAP),
        )
        raw = bench.record(setup)
        if is_red(raw):  # only red runs reach the desk
            persists = kind in ("bench", "both", "software, bench also out") and rnd.random() < 0.5
            return Made(setup, raw, truth, persists)
    raise RuntimeError(f"no red run of kind {kind!r}")


def make(seed: int = 2027) -> list[Made]:
    rnd = random.Random(seed)
    return [make_one(kind, rnd) for kind, n in MIX for _ in range(n)]


def rerun(made: Made, rnd) -> bool:
    """The same test once more: the power cut lands wherever it lands. True if red."""
    fault = made.setup.fault if made.persists else bench.Fault()
    moment = rnd.randrange(100)
    setup = replace(made.setup, fault=fault, cut_in_cycle_us=moment * engine.MOMENT_US, seed=rnd.randrange(1 << 30))
    return is_red(bench.record(setup))


def main(out: str) -> None:
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    truth = {}
    for i, made in enumerate(make()):
        (folder / f"run-{i:03d}.bin").write_bytes(made.raw)
        truth[f"run-{i:03d}"] = made.truth
    (folder / "truth.json").write_text(json.dumps(truth, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
