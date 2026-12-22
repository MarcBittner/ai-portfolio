"""Simulated thruster bench: the compiled motor controller drives a numerical model of a motor and propeller."""

import ctypes
import shutil
import tempfile
from pathlib import Path

SUPPLY_V = 48.0
R_OHM = 0.35
KE = 0.12  # back-EMF V*s/rad, equal to torque constant N*m/A
INERTIA = 0.012
PROP_DRAG = 3.0e-5
STALL_V = 0.02
DT = 0.002
TARGET = 220.0
LIMITS = {"overshoot_pct": 8.0, "settle_s": 1.0, "peak_current_a": 46.0, "recovery_overshoot_pct": 15.0}


def _load(path: Path):
    # dlopen reuses a handle per path, so each run gets its own copy to start from fresh static state.
    tmp = Path(tempfile.mkdtemp(prefix="hil-")) / "dut.so"
    shutil.copy(path, tmp)
    lib = ctypes.CDLL(str(tmp))
    lib.motor_step.restype = ctypes.c_double
    lib.motor_step.argtypes = [ctypes.c_double] * 4
    lib.motor_reset()
    shutil.rmtree(tmp.parent)
    return lib


def simulate(path: Path, seconds: float, jam: tuple[float, float] | None = None) -> dict:
    lib = _load(path)
    speed = current = 0.0
    trace, amps, peak, window = [], [], 0.0, 0.0
    for n in range(int(seconds / DT)):
        t = n * DT
        duty = lib.motor_step(TARGET, speed, current, DT)
        current = max(0.0, (duty * SUPPLY_V - KE * speed) / R_OHM)
        peak = max(peak, current)
        if jam and jam[0] <= t < jam[1]:
            speed = 0.0
            current = duty * SUPPLY_V * STALL_V / R_OHM
        else:
            speed += (KE * current - PROP_DRAG * speed * abs(speed)) / INERTIA * DT
        window = max(window, current)
        if n % 5 == 0:
            trace.append([round(t, 3), round(speed, 1)])
            amps.append([round(t, 3), round(window, 1)])
            window = 0.0
    return {"trace": trace, "amps": amps, "peak": peak}


def _settle(trace, start=0.0) -> float:
    last_out = start
    for t, w in trace:
        if t >= start and abs(w - TARGET) > 0.05 * TARGET:
            last_out = t
    return last_out - start


def _case(name, value, limit, unit) -> dict:
    return {"name": name, "value": round(value, 2), "limit": limit, "unit": unit, "passed": value <= limit}


def run_bench(path: Path) -> dict:
    step = simulate(path, 3.0)
    jam = simulate(path, 5.0, jam=(1.0, 2.0))
    after = [w for t, w in jam["trace"] if t >= 2.0]
    cases = [
        _case("Speed step: overshoot", max(0.0, max(w for _, w in step["trace"]) / TARGET - 1) * 100,
              LIMITS["overshoot_pct"], "%"),
        _case("Speed step: time to settle", _settle(step["trace"]), LIMITS["settle_s"], "s"),
        _case("Speed step: peak motor current", step["peak"], LIMITS["peak_current_a"], "A"),
        _case("Fouled prop freed: overshoot", max(0.0, max(after) / TARGET - 1) * 100,
              LIMITS["recovery_overshoot_pct"], "%"),
    ]
    return {"cases": cases, "passed": all(c["passed"] for c in cases), "target": TARGET,
            "step": step["trace"], "jam": jam["trace"],
            "current": step["amps"], "current_limit": LIMITS["peak_current_a"]}
