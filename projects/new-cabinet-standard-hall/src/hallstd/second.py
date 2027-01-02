"""The second calculation, written apart from the first and before it: nothing clever, only trial.

For every number of cabinets it tries every size, and for the rows every arrangement near even. It
takes the data from hall.py and shares no code with calc.py.
"""

import math
from functools import cache
from itertools import product

from . import hall


def unit_load(rows, lost):
    """kW on each power unit left when one is lost. Every cabinet is put on its feeds one at a time."""
    load = {u: 0.0 for u in hall.UNITS if u != lost}
    for pair, cabinets in zip(hall.ROW_PAIRS, rows):
        live = [u for u in pair if u != lost]
        for _ in range(cabinets):
            for u in live:
                load[u] += 1 / len(live)
    return load


@cache
def arrangement(n):
    low = n // hall.ROWS
    choices = [r for r in product(range(low, min(low + 2, hall.PER_ROW) + 1), repeat=hall.ROWS)
               if sum(r) == n]

    def worst(rows):
        return max(max(unit_load(rows, lost).values()) for lost in hall.UNITS)

    return min(choices, key=lambda rows: (worst(rows), max(rows), rows))


def smallest(key, passes):
    for size in hall.SIZES[key]:
        if size >= hall.REV7[key] and passes(size):
            return size
    return None


def try_number(cab, n):
    """The sizes for n cabinets; None for a type with no size large enough."""
    rows = arrangement(n)
    kw = cab["kw"]
    all_power = n * kw
    water = all_power * cab["water_share"]
    cdu = smallest("cdu", lambda s: s * 4 >= water - 1e-9)
    air = smallest("air", lambda s: s * 5 >= all_power - water - 1e-9)
    plant = 5 * (cdu or hall.SIZES["cdu"][-1]) * 0.02 + 6 * (air or hall.SIZES["air"][-1]) * 0.04
    worst = max(max(unit_load(rows, lost).values()) * kw + plant / 3 for lost in hall.UNITS)
    total = (all_power + plant) / 0.96 + 0.05 * all_power
    amps = 1000 * kw / (math.sqrt(3) * 415 * 0.95)
    litres = max(rows) * water / n * 1.5 if n else 0

    def pipe_carries(inch):
        bore = inch * 0.0254
        return math.pi / 4 * bore * bore * 3 * 60000 >= litres - 1e-9

    return {
        "tap": smallest("tap", lambda s: n == 0 or amps <= 0.8 * s + 1e-9),
        "busway": smallest("busway", lambda s: max(rows) * amps <= 0.8 * s + 1e-9),
        "ups": smallest("ups", lambda s: worst <= s + 1e-9),
        "generator": smallest("generator", lambda s: total <= 4 * 0.9 * s + 1e-9),
        "transformer": smallest("transformer", lambda s: total / 0.95 <= 2 * s + 1e-9),
        "cdu": cdu,
        "pipe": smallest("pipe", pipe_carries),
        "air": air,
        "floor": smallest("floor", lambda s: n == 0 or cab["kg"] <= s),
    }


def solve(cab):
    for n in range(48, -1, -1):
        sizes = try_number(cab, n)
        if None not in sizes.values():
            return {"cabinets": n, "sizes": sizes}
    return {"cabinets": 0, "sizes": dict(hall.REV7)}
