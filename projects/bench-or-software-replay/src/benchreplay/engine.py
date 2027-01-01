"""One play of the test. Time is an integer that this file moves; no clock is read.

What the two computers do comes from the compiled C file of the build. This file only
carries the messages, cuts the power and watches the valve.
"""

import ctypes
import itertools
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

CYCLE_US = 10_000
MESSAGE_US = 500
LIMIT_US = 40_000
CUT_CYCLE = 6
CYCLES = CUT_CYCLE + 9
MOMENTS = 100
MOMENT_US = CYCLE_US // MOMENTS
SOL, CMD = 1, 2
BUILDS = ("3.7", "3.8", "4.1", "4.2", "4.3")
_SOURCE = Path(__file__).resolve().parents[2] / "c"


class _State(ctypes.Structure):
    _fields_ = [("missed", ctypes.c_int32), ("in_command", ctypes.c_int32)]


@cache
def _library_dir() -> Path:
    built = os.environ.get("FC_LIB_DIR")
    if built:
        return Path(built)
    out = Path(tempfile.mkdtemp(prefix="fc-"))
    for build in BUILDS:
        name = "build_" + build.replace(".", "_")
        subprocess.run(
            ["cc", "-O2", "-Wall", "-Werror", "-shared", "-fPIC", "-o", str(out / f"{name}.so"), str(_SOURCE / f"{name}.c")],
            check=True,
            timeout=60,
        )
    return out


@cache
def computers(build: str):
    if build not in BUILDS:
        raise KeyError(build)
    lib = ctypes.CDLL(str(_library_dir() / f"build_{build.replace('.', '_')}.so"))
    lib.fc_look.argtypes = [ctypes.POINTER(_State), ctypes.c_int]
    return lib


def sends(build: str) -> list[tuple[int, int]]:
    """(time in the cycle, what it carries) for computer A."""
    at, kinds = (ctypes.c_int32 * 4)(), (ctypes.c_int32 * 4)()
    n = computers(build).fc_sends(at, kinds)
    return [(at[i], kinds[i]) for i in range(n)]


def cycles_before_takeover(build: str) -> int:
    lib, state = computers(build), _State()
    for silent in range(1, 100):
        if lib.fc_look(ctypes.byref(state), 0):
            return silent
    raise RuntimeError("B never takes over")


@dataclass
class Bench:
    """What the bench did. The defaults are a bench that keeps its promises.

    The delay tables are keyed by the true send time; None means it never arrived.
    """

    cut_us: int
    power_lag_us: int = 0
    line_open_us: int | None = None
    b_clock_us: int = 0
    delay_ab: dict = field(default_factory=dict)
    delay_av: dict = field(default_factory=dict)
    delay_bv: dict = field(default_factory=dict)


@dataclass
class Play:
    a_sends: list  # (t, kind)
    heard: list  # (sent, arrived) of each sign of life B received
    b_looks: list  # (t, silent cycles, in command)
    b_sends: list  # t, true time
    valve: list  # (stamp, "A" or "B", true send time), in stamp order
    wait_us: int
    wait_from_us: int
    wait_to_us: int
    two_us: int

    @property
    def red(self) -> bool:
        return self.wait_us > LIMIT_US or self.two_us > 0


def play(build: str, bench: Bench) -> Play:
    lib = computers(build)
    plan = sends(build)
    power_off = bench.cut_us + bench.power_lag_us
    line_open = bench.cut_us if bench.line_open_us is None else bench.line_open_us
    a_sends, heard, valve = [], [], []
    for cycle in range(CYCLES):
        for at, kind in plan:
            t = cycle * CYCLE_US + at
            if t >= power_off:
                continue
            a_sends.append((t, kind))
            if kind & SOL and t < line_open:
                delay = bench.delay_ab.get(t, MESSAGE_US)
                if delay is not None:
                    heard.append((t, t + delay))
            if kind & CMD:
                delay = bench.delay_av.get(t, MESSAGE_US)
                if delay is not None:
                    valve.append((t + delay, "A", t))
    state, looks, b_sends = _State(), [], []
    previous = -1
    look_at, command_delay = lib.fc_look_at_us(), lib.fc_command_delay_us()
    for cycle in range(CYCLES):
        now = cycle * CYCLE_US + look_at
        got = any(previous < arrived <= now for _, arrived in heard)
        # Before the first possible arrival there is nothing to miss.
        in_command = lib.fc_look(ctypes.byref(state), 1 if got or cycle == 0 else 0)
        looks.append((now, state.missed, in_command))
        previous = now
        if in_command:
            t = now + command_delay
            b_sends.append(t)
            delay = bench.delay_bv.get(t, MESSAGE_US)
            if delay is not None:
                valve.append((t + delay + bench.b_clock_us, "B", t))
    valve.sort()
    wait, wait_from, wait_to, two = measure(valve, CYCLES * CYCLE_US)
    return Play(a_sends, heard, looks, b_sends, valve, wait, wait_from, wait_to, two)


def measure(valve: list, end_us: int) -> tuple[int, int, int, int]:
    """Longest time the valve had no command, and how long two computers commanded it."""
    stamps = [v[0] for v in valve]
    gaps = [(b - a, a, b) for a, b in itertools.pairwise(stamps)]
    if stamps:
        gaps.append((max(0, end_us - stamps[-1] - CYCLE_US), stamps[-1], end_us))
    wait, start, stop = max(gaps, default=(end_us, 0, end_us))
    first_b = next((t for t, who, *_ in valve if who == "B"), None)
    last_a = max((t for t, who, *_ in valve if who == "A"), default=None)
    two = max(0, last_a - first_b) if first_b is not None and last_a is not None else 0
    return wait, start, stop, two


def moment_cut(moment: int) -> int:
    return CUT_CYCLE * CYCLE_US + moment * MOMENT_US


@cache
def all_moments(build: str) -> tuple[Play, ...]:
    """The build at all 100 moments, on a bench that keeps its promises."""
    return tuple(play(build, Bench(cut_us=moment_cut(m))) for m in range(MOMENTS))


def red_moments(build: str) -> list[int]:
    return [m for m, p in enumerate(all_moments(build)) if p.red]
