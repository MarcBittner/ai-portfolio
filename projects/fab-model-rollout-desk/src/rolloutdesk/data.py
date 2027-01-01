"""Six invented fabs: raw sensor traces of an etch step, and bad wafers confirmed afterwards."""
from dataclasses import dataclass

import numpy as np

# The recipe: step name, start and end in seconds, and the level of pressure (mTorr),
# reflected RF power (W) and helium flow (sccm) the chamber settles at.
RECIPE = (("stabilise", 0, 5, (38.0, 14.0, 17.0)), ("main etch", 5, 35, (40.0, 12.0, 18.0)),
          ("over etch", 35, 50, (38.5, 10.5, 17.5)))
NOISE = np.array([0.4, 1.5, 0.3])
WAFER_TO_WAFER = np.array([0.12, 0.40, 0.15])
WAFERS_IN_LOT, SETUP_LOTS, JUDGED_LOTS = 13, 6, 20


@dataclass(frozen=True)
class Fab:
    id: str
    name: str
    hz: int
    version: str
    gauge_offset: float  # mTorr the pressure gauge reads high
    faults: tuple[tuple[str, int], ...]
    promised: bool = False


FABS = (
    Fab("alder", "Alder Point", 2, "8.3", 0.0, (("clamp leak", 11), ("match drift", 11), ("gas leak", 8))),
    Fab("brack", "Brackwater", 1, "8.3", 0.0, (("clamp leak", 11), ("match drift", 10), ("gas leak", 9))),
    Fab("corran", "Corran Flats", 5, "8.2", 0.0, (("clamp leak", 9), ("match drift", 13), ("gas leak", 7))),
    Fab("dun", "Dunmere", 2, "8.3", 0.55, (("clamp leak", 11), ("match drift", 9), ("gas leak", 8)), True),
    Fab("east", "Eastholm", 2, "8.1", 0.0, (("clamp leak", 9), ("match drift", 9), ("arc", 12))),
    Fab("fen", "Fenwick Ridge", 2, "7.4", 0.0, (("clamp leak", 3), ("match drift", 2))),
)
LAB = "alder"
SEED = 4700  # chosen so that each check fails at some fab; the scores themselves are computed


def fab_rows(fab: Fab, number: int) -> tuple[list[tuple], dict[str, np.ndarray]]:
    """Wafer rows, and the trace as columns."""
    rng = np.random.default_rng(SEED + number)
    first = number * 1000
    total = WAFERS_IN_LOT * (SETUP_LOTS + JUDGED_LOTS)
    setup = WAFERS_IN_LOT * SETUP_LOTS
    fault = [""] * total
    names = [name for name, count in fab.faults for _ in range(count)]
    for place, name in zip(rng.choice(np.arange(setup, total), len(names), replace=False), names, strict=True):
        fault[place] = name

    t = np.arange(0, RECIPE[-1][2], 1 / fab.hz)
    which = np.searchsorted([s[2] for s in RECIPE], t, side="right")
    level = np.array([s[3] for s in RECIPE])[which]
    steps = np.array([s[0] for s in RECIPE])[which]
    main = steps == "main etch"

    wafers, traces = [], []
    for i in range(total):
        lot = f"{fab.name[0]}{i // WAFERS_IN_LOT + 1:02d}"
        x = level + rng.normal(0, WAFER_TO_WAFER, 3) + rng.normal(0, 1, (len(t), 3)) * NOISE
        x[:, 0] += fab.gauge_offset
        size = rng.uniform(0.9, 1.25)
        if fault[i] == "clamp leak":  # helium escapes under the wafer
            x[main, 2] += 0.90 * size
        elif fault[i] == "gas leak":
            x[main, 0] += 0.78 * size
        elif fault[i] == "match drift":  # reflected power climbs in the last part of the step
            x[:, 1] += np.where(main, np.clip(t - 19, 0, None) * 0.48 * size, 0)
        elif fault[i] == "arc":  # one short spike
            x[rng.choice(np.flatnonzero(main)), 1] += 11.5 * size
        wafers.append((first + i, fab.id, lot, f"{lot}-{i % WAFERS_IN_LOT + 1:02d}", int(i < setup),
                       int(bool(fault[i])), fault[i]))
        traces.append(np.round(x, 3))
    x = np.concatenate(traces)
    return wafers, {"wafer": np.repeat(np.arange(first, first + total), len(t)), "n": np.tile(np.arange(len(t)), total),
                    "t": np.tile(t, total), "step": np.tile(steps, total), "x": x}
