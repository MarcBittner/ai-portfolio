"""The planning agent: answer "can we add more load, what must change, what could go wrong?".

It plans against the fitted model, checks every intermediate state against equipment and safety limits,
then executes one step at a time against the facility and rolls back when readings leave the prediction.
"""

from dataclasses import replace

import numpy as np

from . import plant
from .model import ThermalModel

SUPPLY_STEP = 1.0
FAN_STEP = 0.10
LOAD_STEP = 10.0
RESIDUAL_LIMIT = 1.5


def violations(model: ThermalModel, state: plant.State, limit: float = plant.INLET_LIMIT) -> list[dict]:
    """Every limit the state breaks, using the model's upper bound (estimate + 2 standard errors)."""
    loads = np.array(state.loads)
    found = []
    upper = model.upper(state)
    worst = int(upper.argmax())
    if upper[worst] > limit:
        found.append({"limit": "rack inlet temperature",
                      "detail": f"{plant.RACKS[worst]} could reach {upper[worst]:.1f} °C (limit {limit:.0f} °C)"})
    for row, name in enumerate("AB"):
        kw = loads[plant.ROW == row].sum()
        if kw > plant.BUSWAY_LIMIT_KW + 1e-6:
            found.append({"limit": "row busway",
                          "detail": f"row {name} {kw:.0f} kW over {plant.BUSWAY_LIMIT_KW:.0f} kW continuous"})
    if loads.max() > plant.RACK_LIMIT_KW + 1e-6:
        found.append({"limit": "rack power",
                      "detail": f"{plant.RACKS[int(loads.argmax())]} over {plant.RACK_LIMIT_KW:.0f} kW"})
    if loads.sum() > plant.UPS_LIMIT_KW + 1e-6:
        found.append({"limit": "UPS", "detail": f"{loads.sum():.0f} kW over {plant.UPS_LIMIT_KW:.0f} kW"})
    capacity = plant.cooling_capacity_kw(state.supply, state.fan, state.units)
    if loads.sum() > capacity + 1e-6:
        found.append({"limit": "cooling capacity",
                      "detail": f"{loads.sum():.0f} kW of heat, {capacity:.0f} kW of cooling"})
    return found


def place(model: ThermalModel, state: plant.State, add_kw: float, rows: str) -> tuple[np.ndarray, float]:
    """Add load 1 kW at a time to the coolest rack that still has power headroom."""
    loads = np.array(state.loads)
    allowed = [i for i in range(12) if "AB"[plant.ROW[i]] in rows]
    remaining = add_kw
    while remaining > 1e-6:
        chunk = min(1.0, remaining)
        open_racks = [i for i in allowed
                      if loads[i] + chunk <= plant.RACK_LIMIT_KW
                      and loads[plant.ROW == plant.ROW[i]].sum() + chunk <= plant.BUSWAY_LIMIT_KW
                      and loads.sum() + chunk <= plant.UPS_LIMIT_KW]
        if not open_racks:
            break
        upper = model.upper(plant.with_loads(state, loads))
        best = min(open_racks, key=lambda i: upper[i])
        loads[best] += chunk
        remaining -= chunk
    return loads, remaining


def best_setpoints(model: ThermalModel, state: plant.State) -> plant.State | None:
    """Lowest cooling power among all allowed setpoints that keep every limit."""
    best, best_kw = None, float("inf")
    it_kw = sum(state.loads)
    for supply in np.arange(plant.SUPPLY_RANGE[0], plant.SUPPLY_RANGE[1] + 0.01, 0.5):
        for fan in np.arange(plant.FAN_RANGE[0], plant.FAN_RANGE[1] + 0.001, 0.05):
            candidate = replace(state, supply=float(supply), fan=round(float(fan), 2))
            kw = plant.cooling_power_kw(it_kw, candidate.supply, candidate.fan, candidate.units)
            if kw < best_kw and not violations(model, candidate):
                best, best_kw = candidate, kw
    return best


def after_failure(state: plant.State) -> plant.State:
    """One CRAH lost, the other two go to full speed."""
    return replace(state, units=(1.0, 0.0, 1.0), fan=1.0)


def solve(model: ThermalModel, start: plant.State, add_kw: float, rows: str, need_n1: bool):
    loads, unplaced = place(model, start, add_kw, rows)
    if unplaced > 1e-6:
        return None, loads, unplaced
    target = best_setpoints(model, plant.with_loads(start, loads))
    if target and need_n1 and violations(model, after_failure(target), plant.RIDE_THROUGH_LIMIT):
        target = None
    return target, loads, 0.0


def usable_kw(model: ThermalModel, start: plant.State, rows: str, need_n1: bool) -> float:
    lo, hi = 0, int(plant.UPS_LIMIT_KW)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if solve(model, start, mid, rows, need_n1)[0]:
            lo = mid
        else:
            hi = mid - 1
    return float(lo)


def blockers(model: ThermalModel, start: plant.State, add_kw: float, rows: str, need_n1: bool) -> list[str]:
    loads, unplaced = place(model, start, add_kw, rows)
    if unplaced > 1e-6:
        out = []
        for row, name in enumerate("AB"):
            kw = loads[plant.ROW == row].sum()
            if name in rows and kw > plant.BUSWAY_LIMIT_KW - 1:
                out.append(f"Row {name} busway is full at {kw:.0f} of {plant.BUSWAY_LIMIT_KW:.0f} kW.")
        if loads.sum() > plant.UPS_LIMIT_KW - 1:
            out.append(f"The UPS is full at {loads.sum():.0f} of {plant.UPS_LIMIT_KW:.0f} kW.")
        return out or ["The racks in this row are at their power limit."]
    coldest = replace(plant.with_loads(start, loads), supply=plant.SUPPLY_RANGE[0], fan=1.0)
    hard = violations(model, coldest)
    if hard:
        return [f"Even with coldest air and full fans: {v['detail']}." for v in hard]
    lost = violations(model, after_failure(coldest), plant.RIDE_THROUGH_LIMIT)
    return [f"With one CRAH failed: {v['detail']}." for v in lost]


def _move(state: plant.State, supply: float, fan: float) -> list[tuple[str, plant.State]]:
    steps = []
    while abs(state.fan - fan) > 1e-6 or abs(state.supply - supply) > 1e-6:
        new_supply = state.supply + float(np.clip(supply - state.supply, -SUPPLY_STEP, SUPPLY_STEP))
        new_fan = round(state.fan + float(np.clip(fan - state.fan, -FAN_STEP, FAN_STEP)), 2)
        state = replace(state, supply=new_supply, fan=new_fan)
        steps.append((f"Set supply air to {new_supply:.1f} °C and CRAH fans to {new_fan:.0%}", state))
    return steps


def ramp(start: plant.State, target: plant.State, loads: np.ndarray) -> list[tuple[str, plant.State]]:
    """Extra cooling first, then load, then any saving, each move within the equipment ramp rate."""
    steps = _move(start, min(start.supply, target.supply), max(start.fan, target.fan))
    state = steps[-1][1] if steps else start
    begin = np.array(state.loads)
    total = float((loads - begin).sum())
    parts = int(np.ceil(total / LOAD_STEP - 1e-9))
    for k in range(1, parts + 1):
        state = plant.with_loads(state, begin + (loads - begin) * k / parts)
        steps.append((f"Energise {total / parts:.0f} kW of new servers ({total * k / parts:.0f} of {total:.0f} kW)",
                      state))
    return steps + _move(state, target.supply, target.fan)


def risks(model: ThermalModel, state: plant.State) -> list[str]:
    temp, sd = model.inlets(state)
    out = []
    failed = after_failure(state)
    lost = model.upper(failed)
    worst = int(lost.argmax())
    verdict = "stays inside" if not violations(model, failed, plant.RIDE_THROUGH_LIMIT) else "breaks"
    out.append(f"One CRAH fails: with the other two at full speed, {plant.RACKS[worst]} could reach "
               f"{lost[worst]:.1f} °C. The pod {verdict} the ride-through limits.")
    blind = [i for i in range(12) if plant.RACKS[i] not in plant.SENSORED]
    hot = max(blind, key=lambda i: temp[i] + 2 * sd[i])
    out.append(f"{plant.RACKS[hot]} has no sensor: estimate {temp[hot]:.1f} °C ± {2 * sd[hot]:.1f}. "
               "Put a sensor there before trusting the last kilowatts.")
    loads = np.array(state.loads)
    row = max((0, 1), key=lambda r: loads[plant.ROW == r].sum())
    out.append(f"Row {'AB'[row]} busway ends at {loads[plant.ROW == row].sum():.0f} of "
               f"{plant.BUSWAY_LIMIT_KW:.0f} kW continuous.")
    return out


def ask(model: ThermalModel, add_kw: float, rows: str, need_n1: bool) -> dict:
    start = plant.today()
    target, loads, _ = solve(model, start, add_kw, rows, need_n1)
    usable = usable_kw(model, start, rows, need_n1)
    result = {"add_kw": add_kw, "rows": rows, "need_n1": need_n1, "usable_kw": usable,
              "feasible": target is not None, "plan": [], "risks": [], "blockers": []}
    if target is None:
        result["blockers"] = blockers(model, start, add_kw, rows, need_n1)
        return result
    for text, state in ramp(start, target, loads):
        result["plan"].append({"action": text, "max_upper": float(model.upper(state).max()),
                               "ok": not violations(model, state)})
    before = plant.cooling_power_kw(sum(start.loads), start.supply, start.fan, start.units)
    after = plant.cooling_power_kw(float(loads.sum()), target.supply, target.fan, target.units)
    result |= {
        "risks": risks(model, target),
        "supply": target.supply, "fan": target.fan,
        "cooling_kw_before": before, "cooling_kw_after": after,
        "placement": {plant.RACKS[i]: round(float(loads[i] - start.loads[i]), 1)
                      for i in range(12) if loads[i] - start.loads[i] > 0.05},
    }
    return result


def execute(model: ThermalModel, add_kw: float, rows: str, need_n1: bool, fault: str, seed: int = 3) -> dict:
    start = plant.today()
    target, loads, _ = solve(model, start, add_kw, rows, need_n1)
    if target is None:
        return {"status": "refused", "log": [{"tool": "plan", "text": "No safe plan exists. Nothing was changed."}],
                "final": None}
    rng = np.random.default_rng(seed)
    steps = ramp(start, target, loads)
    strike = max(1, len(steps) // 2)
    log, done = [], [start]
    status = "completed"
    for n, (text, wanted) in enumerate(steps, 1):
        gap = fault == "blanking" and n >= strike
        unit = 0.3 if fault == "crah" and n >= strike else 1.0
        if violations(model, wanted):
            log.append({"tool": "check_limits", "text": f"Step {n} would break a limit. Stopped before acting."})
            status = "stopped"
            break
        log.append({"tool": "check_limits", "text": f"Step {n}/{len(steps)} is inside every limit."})
        actual = replace(wanted, units=(1.0, unit, 1.0))
        log.append({"tool": "act", "text": text})
        readings = plant.read_sensors(actual, rng, blanking_gap=gap)
        predicted, _ = model.inlets(wanted)
        name, miss = max(((r, t - predicted[plant.RACKS.index(r)]) for r, t in readings.items()),
                         key=lambda item: item[1])
        hottest = max(readings.values())
        if miss > RESIDUAL_LIMIT or hottest > plant.INLET_LIMIT:
            log.append({"tool": "verify", "text": f"{name} reads {readings[name]:.1f} °C, {miss:+.1f} °C from the "
                        "model. The facility is not behaving as planned."})
            safe = replace(done[-1], fan=1.0, supply=plant.SUPPLY_RANGE[0])
            after = plant.true_inlets(replace(safe, units=(1.0, unit, 1.0)), blanking_gap=gap)
            log.append({"tool": "rollback", "text": f"Back to the last verified load, fans to 100%, supply to "
                        f"{plant.SUPPLY_RANGE[0]:.0f} °C. Hottest inlet now {after.max():.1f} °C. "
                        "Operator paged to inspect before retrying."})
            status = "rolled_back"
            done.append(safe)
            break
        log.append({"tool": "verify", "text": f"Hottest sensor {hottest:.1f} °C, largest miss {miss:+.1f} °C."})
        done.append(actual)
    return {"status": status, "log": log, "final": {"it_kw": sum(done[-1].loads), "supply": done[-1].supply,
                                                    "fan": done[-1].fan}}
