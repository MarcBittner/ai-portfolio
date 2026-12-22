import time
from itertools import pairwise

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .rules import score
from .scenario import DAYS, SLOTS, Scenario


def program(s: Scenario) -> tuple[list[tuple[int, str]], list[float], list[tuple[str, list[int], float, float]]]:
    """The same rules as the quadratic model, written as a 0/1 linear program."""
    keys = s.available()
    cost = [0.0 if s.drivers[i].prefers in ("either", slot[4:]) else 1.0 for i, slot in keys]
    at = {k: n for n, k in enumerate(keys)}
    rows = []
    for slot in SLOTS:
        cols = [at[i, slot] for i in range(len(s.drivers)) if (i, slot) in at]
        rows.append((f"cover_{slot.replace('-', '_')}", cols, s.demand[slot], s.demand[slot]))
    pairs = [(f"{d}-AM", f"{d}-PM", f"oneaday_{d}") for d in DAYS]
    if s.rest_rule:
        pairs += [(f"{a}-PM", f"{b}-AM", f"rest_{a}") for a, b in pairwise(DAYS)]
    for i, d in enumerate(s.drivers):
        for first, second, label in pairs:
            if (i, first) in at and (i, second) in at:
                rows.append((f"{label}_d{i + 1}", [at[i, first], at[i, second]], 0, 1))
        rows.append((f"hours_d{i + 1}", [at[i, t] for t in SLOTS if (i, t) in at], d.min_shifts, d.max_shifts))
    return keys, cost, rows


def solve(s: Scenario) -> dict:
    keys, cost, rows = program(s)
    started = time.perf_counter()
    feasible, roster = False, set()
    if keys:
        a = np.zeros((len(rows), len(keys)))
        for r, (_, cols, _, _) in enumerate(rows):
            a[r, cols] = 1
        result = milp(
            c=np.array(cost),
            constraints=LinearConstraint(a, [lo for *_, lo, _ in rows], [hi for *_, hi in rows]),
            integrality=np.ones(len(keys)),
            bounds=Bounds(0, 1),
            options={"time_limit": 10},
        )
        if result.x is not None:
            feasible, roster = True, {k for k, x in zip(keys, result.x) if x > 0.5}
    out = score(s, roster) if feasible else {}
    return {"feasible": feasible, "solve_ms": round((time.perf_counter() - started) * 1000), **out}


def to_lp(s: Scenario) -> str:
    """LP file format, which CPLEX, Gurobi and HiGHS all read."""
    keys, cost, rows = program(s)
    names = [f"x_d{i + 1}_{slot.replace('-', '_')}" for i, slot in keys]
    lines = ["Minimize", " obj: " + (" + ".join(n for n, c in zip(names, cost) if c) or f"0 {names[0]}"), "Subject To"]
    for label, cols, lo, hi in rows:
        if not cols:
            continue
        lhs = " + ".join(names[c] for c in cols)
        if lo == hi:
            lines.append(f" {label}: {lhs} = {lo:g}")
        else:
            lines.append(f" {label}_max: {lhs} <= {hi:g}")
            if lo > 0:
                lines.append(f" {label}_min: {lhs} >= {lo:g}")
    lines += ["Binaries", " " + "\n ".join(names), "End", ""]
    return "\n".join(lines)
