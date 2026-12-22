"""The pod: layout, limits, and the simulator that stands in for the real facility.

Only `true_inlets` knows the real thermal coefficients. The model and the agents see telemetry.
"""

from dataclasses import dataclass, replace

import numpy as np

RACKS = [f"{row}{n}" for row in "AB" for n in range(1, 7)]
ROW = np.array([0] * 6 + [1] * 6)
IS_END = np.array([n in (1, 6) for _ in "AB" for n in range(1, 7)])
SENSORED = ["A1", "A3", "A5", "B1", "B3", "B4"]
BASE_LOAD = np.array([9.0, 11, 12, 12, 10, 8, 14, 15, 17, 16, 14, 13])

INLET_LIMIT = 27.0
RIDE_THROUGH_LIMIT = 32.0
RACK_LIMIT_KW = 22.0
BUSWAY_LIMIT_KW = 104.0
UPS_LIMIT_KW = 200.0
CRAH_UNITS = 3
CRAH_AIR_KGS = 8.0
CRAH_COOL_KW = 90.0
CRAH_FAN_KW = 7.5
SUPPLY_RANGE = (16.0, 24.0)
FAN_RANGE = (0.4, 1.0)

_B0 = np.array([1.5, 1.0, 0.9, 1.0, 1.1, 1.7, 1.6, 1.2, 1.0, 1.1, 1.3, 1.9])
_B1 = np.array([0.11, 0.10, 0.10, 0.11, 0.10, 0.12, 0.12, 0.11, 0.12, 0.11, 0.11, 0.13])
_B2 = np.array([5.6, 4.2, 3.9, 4.1, 4.4, 5.9, 6.2, 4.8, 4.5, 4.9, 5.0, 6.4])


@dataclass(frozen=True)
class State:
    loads: tuple
    supply: float = 18.0
    fan: float = 0.65
    units: tuple = (1.0, 1.0, 1.0)


def today() -> State:
    return State(loads=tuple(float(x) for x in BASE_LOAD))


def air_ratio(loads: np.ndarray, fan: float, units: tuple) -> float:
    """Air the servers pull divided by air the CRAH units push (12 K server temperature rise)."""
    return float(loads.sum() / (1.005 * 12.0) / (CRAH_AIR_KGS * fan * max(sum(units), 0.1)))


def cooling_capacity_kw(supply: float, fan: float, units: tuple) -> float:
    return CRAH_COOL_KW * sum(units) * (0.4 + 0.6 * fan) * (1 + 0.03 * (supply - 18))


def cooling_power_kw(it_kw: float, supply: float, fan: float, units: tuple) -> float:
    fans = CRAH_FAN_KW * sum(units) * fan**3
    cop = 4.2 + 0.25 * (supply - 18)
    return fans + (it_kw + fans) / cop


def true_inlets(state: State, blanking_gap: bool = False) -> np.ndarray:
    loads = np.array(state.loads)
    ratio = air_ratio(loads, state.fan, state.units)
    b2 = _B2.copy()
    if blanking_gap:
        b2[RACKS.index("B3")] += 5.0
    short = max(0.0, ratio - 1.0)
    return state.supply + _B0 + _B1 * loads + b2 * ratio**2 + 9.0 * short


def read_sensors(state: State, rng: np.random.Generator, **faults) -> dict:
    temps = true_inlets(state, **faults) + rng.normal(0, 0.25, len(RACKS))
    return {r: float(temps[RACKS.index(r)]) for r in SENSORED}


def telemetry(days: int = 7, seed: int = 7, dropout: float = 0.18) -> list[dict]:
    """15-minute samples from six of twelve racks, with sensor noise and missing readings."""
    rng = np.random.default_rng(seed)
    rows = []
    for step in range(days * 96):
        day, slot = divmod(step, 96)
        swing = 1 + 0.12 * np.sin((slot - 36) / 96 * 2 * np.pi) + rng.normal(0, 0.03)
        loads = BASE_LOAD * swing * rng.normal(1, 0.06, len(RACKS))
        state = State(
            loads=tuple(loads),
            supply=19.0 if day == 2 else 17.5 if day == 5 else 18.0,
            fan=0.55 if day == 3 else 0.75 if day == 4 else 0.65,
        )
        temps = read_sensors(state, rng)
        temps = {r: (None if rng.random() < dropout else t) for r, t in temps.items()}
        rows.append({"loads": loads, "supply": state.supply, "fan": state.fan, "temps": temps})
    return rows


def with_loads(state: State, loads: np.ndarray) -> State:
    return replace(state, loads=tuple(float(x) for x in loads))
