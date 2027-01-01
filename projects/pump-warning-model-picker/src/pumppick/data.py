"""The made-up pump firm: two years of daily readings, and how they are cut into parts."""

from typing import NamedTuple

import numpy as np

PUMPS, DAYS, SEED = 40, 730, 25
AHEAD = 3  # a warning counts when it comes 1 to 3 days before the failure
PAST = 14
AFTER_THE_FACT = "repair_code"
SENSORS = ["vibration", "bearing_temp", "motor_current", "outlet_pressure", "flow"]
FEATURES = (
    [f"{s}_change" for s in SENSORS]
    + [f"{s}_3day_change" for s in SENSORS]
    + ["pressure_gap", "flow_gap"]
)
# Whole weeks, so that no pump-week can be cut in two.
PARTS = {"train": (18, 0, 364), "threshold": (10, 364, 490), "test": (12, 490, DAYS)}


class Rows(NamedTuple):
    x: np.ndarray
    y: np.ndarray
    pump: np.ndarray
    day: np.ndarray
    fails: list


def readings(seed=SEED):
    rng = np.random.default_rng(seed)
    base = {"vibration": 3.0, "bearing_temp": 60.0, "motor_current": 20.0,
            "outlet_pressure": 5.0, "flow": 100.0}
    spread = {"vibration": 0.4, "bearing_temp": 4.0, "motor_current": 1.5,
              "outlet_pressure": 0.4, "flow": 8.0}
    noise = {"vibration": 0.22, "bearing_temp": 1.5, "motor_current": 0.5,
             "outlet_pressure": 0.12, "flow": 2.5}
    season = 3.0 * np.sin(np.arange(DAYS) * 2 * np.pi / 365)
    out = {k: [] for k in ["pump", "day", *SENSORS, AFTER_THE_FACT, "failed"]}
    for pump in range(1, PUMPS + 1):
        v = {s: base[s] + rng.normal(0, spread[s]) + rng.normal(0, noise[s], DAYS)
             for s in SENSORS}
        v["bearing_temp"] += season
        code = np.zeros(DAYS, int)
        failed = np.zeros(DAYS, int)
        # Harmless spikes: one reading alone jumps, which is not how a fault looks.
        for s, size in (("vibration", 1.2), ("bearing_temp", 7.0), ("outlet_pressure", 0.6)):
            for d in rng.choice(DAYS, 14, replace=False):
                v[s][d] += size * rng.choice([1, 1, -1])
        day = int(rng.integers(20, 100))
        while day < DAYS:
            failed[day] = 1
            kind = rng.choice(["bearing", "blockage", "sudden"], p=[0.45, 0.45, 0.10])
            length = int(rng.integers(2, 7))
            strength = rng.uniform(0.5, 1.5)
            side = rng.choice([-1, 1])  # a blocked line reads high, a dry one low
            for back in range(1, length + 1):
                d = day - back
                grow = strength * (1 - (back - 1) / length)
                if kind == "bearing":
                    v["vibration"][d] += 1.3 * grow
                    v["bearing_temp"][d] += 6.0 * grow
                elif kind == "blockage":
                    v["outlet_pressure"][d] += side * 0.65 * grow
                    v["flow"][d] -= 11.0 * grow
                    v["motor_current"][d] += side * 1.2 * grow
            # Filled in by the mechanic at the repair and joined back onto the days before.
            code[max(day - AHEAD, 0) : day + 1] = {"bearing": 1, "blockage": 2, "sudden": 3}[kind]
            day += int(rng.integers(40, 170))
        out["pump"].append(np.full(DAYS, pump))
        out["day"].append(np.arange(DAYS))
        out[AFTER_THE_FACT].append(code)
        out["failed"].append(failed)
        for s in SENSORS:
            out[s].append(np.round(v[s], 3))
    return {k: np.concatenate(v) for k, v in out.items()}


def features(rows):
    """Each reading against the same pump's own earlier days, never a later one."""
    x, y, pumps, days, fails = [], [], [], [], []
    for pump in np.unique(rows["pump"]):
        of = rows["pump"] == pump
        day = rows["day"][of]
        failed = rows["failed"][of]
        values = np.stack([rows[s][of] for s in SENSORS], axis=1)
        fails += [(int(pump), int(d)) for d in day[failed == 1]]
        for i in range(PAST + 3, len(day)):
            if failed[i]:
                continue  # the pump is already down
            usual = np.median(values[i - PAST - 3 : i - 3], axis=0)
            now = values[i] - usual
            recent = values[i - 2 : i + 1].mean(axis=0) - usual
            x.append([*now, *recent, abs(recent[3]), abs(recent[4])])
            y.append(int(failed[i + 1 : i + 1 + AHEAD].any()))
            pumps.append(int(pump))
            days.append(int(day[i]))
    return Rows(np.array(x), np.array(y), np.array(pumps), np.array(days), fails)


def split(rows, seed=SEED):
    order = np.random.default_rng(seed + 1).permutation(np.arange(1, PUMPS + 1))
    parts, used = {}, 0
    for name, (count, first, end) in PARTS.items():
        pumps = order[used : used + count]
        used += count
        keep = np.isin(rows.pump, pumps) & (rows.day >= first) & (rows.day < end)
        # The last days of the file have no known future.
        keep &= rows.day < DAYS - AHEAD
        fails = [(p, d) for p, d in rows.fails if p in pumps and first + AHEAD <= d < end]
        parts[name] = Rows(rows.x[keep], rows.y[keep], rows.pump[keep], rows.day[keep], fails)
    return parts
