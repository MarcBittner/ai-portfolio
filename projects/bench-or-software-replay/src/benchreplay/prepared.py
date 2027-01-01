"""The eight red runs a visitor can choose from. All made up."""

from dataclasses import dataclass
from functools import cache

from . import bench
from . import recording as rec


@dataclass(frozen=True)
class Run:
    key: str
    when: str
    setup: bench.Setup


def _run(key, when, build, released, bench_no, cut, seed, fault=None, first_count=100):
    return Run(key, when, bench.Setup(build, released, bench_no, cut, fault or bench.Fault(), seed, first_count))


RUNS = (
    _run("sat-0214", "Sat 02:14", "4.2", "4.1", 1, 1300, 11),
    _run("sat-0547", "Sat 05:47", "4.3", "4.1", 3, 6200, 12),
    _run("sat-1105", "Sat 11:05", "4.2", "4.1", 3, 1400, 13, bench.Fault(slow_bv_us=900)),
    _run("sat-1652", "Sat 16:52", "4.2", "4.1", 2, 7000, 14, bench.Fault(slow_ab_us=4600)),
    _run("sat-2338", "Sat 23:38", "4.1", "4.1", 1, 8800, 15, bench.Fault(power_lag_us=34_000)),
    _run("sun-0419", "Sun 04:19", "4.1", "4.1", 3, 2000, 16, bench.Fault(b_clock_us=6400)),
    _run(
        "sun-0930", "Sun 09:30", "4.1", "4.1", 1, 3000, 17,
        bench.Fault(lost=tuple((apid, -1, 0) for apid in bench.ALL_LOGS)),
    ),
    # The counts pass 16383 during this run and nothing is lost.
    _run("sun-1507", "Sun 15:07", "3.8", "3.7", 1, 1200, 18, first_count=rec.WRAP - 5),
)
BY_KEY = {r.key: r for r in RUNS}


@cache
def recording_of(key: str) -> bytes:
    return bench.record(BY_KEY[key].setup)
