"""The first calculation: exchange what is too small and calculate again until nothing changes."""

import math
from functools import cache
from itertools import product

from . import hall

EPS = 1e-9


def worst_unit(row_kw, plant_kw):
    """(kW, unit lost, unit carrying): the most any power unit carries with one of the four out."""
    worst = (0.0, "A", "B")
    for lost in hall.UNITS:
        for unit in hall.UNITS.replace(lost, ""):
            # A row that hung on the lost unit moves whole to its partner.
            load = sum(kw if lost in pair else kw / 2
                       for pair, kw in zip(hall.ROW_PAIRS, row_kw) if unit in pair)
            load += plant_kw / (len(hall.UNITS) - 1)
            if load > worst[0] + EPS:
                worst = (load, lost, unit)
    return worst


@cache
def best_rows(n):
    """Cabinets per row that load the worst power unit least; only near-even rows can do that."""
    low = n // hall.ROWS
    span = range(low, min(low + 2, hall.PER_ROW) + 1)
    choices = (r for r in product(span, repeat=hall.ROWS) if sum(r) == n)

    def hardest(r):
        return worst_unit(r, 0)[0], max(r), tuple(-x for x in r)

    return min(choices, key=hardest)


def pipe_limit(inch):
    """kW one row pipe carries at the design flow and speed."""
    metres = hall.BORE_MM[inch] / 1000
    litres_a_minute = math.pi / 4 * metres**2 * hall.WATER_SPEED * 60000
    return litres_a_minute / hall.LITRES_PER_KW_MIN


def amps(kw):
    return kw * 1000 / (math.sqrt(3) * hall.VOLTS * hall.POWER_FACTOR)


def loads(cab, rows, sizes):
    """Every load of the hall with these cabinets and this plant, and what each type must therefore be."""
    n, kw = sum(rows), cab["kw"]
    cabinets_kw = n * kw
    water = cabinets_kw * cab["water_share"]
    air = cabinets_kw - water
    pumps = hall.COUNT["cdu"] * sizes["cdu"] * hall.PUMP_SHARE
    fans = hall.COUNT["air"] * sizes["air"] * hall.FAN_SHARE
    unit_kw, lost, carrier = worst_unit([r * kw for r in rows], pumps + fans)
    ups_total = cabinets_kw + pumps + fans
    outside = cabinets_kw * hall.OUTSIDE_COOLERS
    total = ups_total / hall.UPS_EFFICIENCY + outside
    fullest = max(rows)
    need = {
        "tap": amps(kw) / hall.AMP_LIMIT if n else 0,
        "busway": fullest * amps(kw) / hall.AMP_LIMIT,
        "ups": unit_kw,
        "generator": total / 4 / hall.GENERATOR_LIMIT,
        "transformer": total / hall.TRANSFORMER_PF / 2,
        "cdu": water / 4,
        "pipe": fullest * kw * cab["water_share"],
        "air": air / 5,
        "floor": cab["kg"] if n else 0,
    }
    sums = {"amps": amps(kw), "fullest": fullest, "n": n, "water": water, "air": air, "pumps": pumps,
            "fans": fans, "lost": lost, "carrier": carrier, "ups_total": ups_total, "outside": outside,
            "total": total}
    return need, sums


def capacity(key, size):
    return pipe_limit(size) if key == "pipe" else size


def carries(key, size, need):
    return need <= capacity(key, size) + EPS


def size_hall(cab, n=48, fixed=None):
    """Start from revision 7 and exchange until nothing changes. Sizes only go up, so it ends.

    A type in `fixed` is already delivered or poured and keeps that size.
    """
    fixed = fixed or {}
    rows, current, rounds = best_rows(n), hall.REV7 | fixed, []
    while True:
        need, sums = loads(cab, rows, current)
        changes = {}
        for key in hall.KEYS:
            if key in fixed or carries(key, current[key], need[key]):
                continue
            larger = [s for s in hall.SIZES[key] if s > current[key]]
            enough = [s for s in larger if carries(key, s, need[key])]
            if larger:
                # With no size large enough the largest still counts in the loads of the others.
                changes[key] = enough[0] if enough else larger[-1]
        rounds.append({"need": need, "changes": changes})
        if not changes:
            break
        current = current | changes
    failing = [k for k in hall.KEYS if not carries(k, current[k], need[k])]
    return {"rows": rows, "rounds": rounds, "need": need, "sums": sums, "installed": current,
            "sizes": {k: None if k in failing else current[k] for k in hall.KEYS}, "none": failing}


def fits(cab, fixed=None):
    """The most cabinets the hall holds when every type has a size large enough."""
    return next((n for n in range(hall.CABINETS_IN_HALL, -1, -1)
                 if not size_hall(cab, n, fixed)["none"]), 0)


def study(cab):
    """The whole answer for one cabinet: 48 of them, and how many fit if 48 do not."""
    full = size_hall(cab)
    cabinets = fits(cab)
    if not cabinets:
        sizes = dict(hall.REV7)
    else:
        sizes = full["sizes"] if cabinets == 48 else size_hall(cab, cabinets)["sizes"]
    first = full["rounds"][0]["changes"]
    later = {k for r in full["rounds"][1:] for k in r["changes"]}
    chain_only = [k for k in hall.KEYS if k in later and k not in first]
    return {
        "cabinets": cabinets, "sizes": sizes, "sizes_at_48": full["sizes"], "none": full["none"],
        "rounds": full["rounds"], "need": full["need"], "sums": full["sums"], "rows": full["rows"],
        "installed": full["installed"], "chain_only": chain_only,
        "changed": [k for k in hall.KEYS if full["sizes"][k] != hall.REV7[k]],
    }
