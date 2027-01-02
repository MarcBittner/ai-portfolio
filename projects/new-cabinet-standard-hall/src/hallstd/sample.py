"""60 other made-up cabinets, each answered by both calculations. A disagreement is shown, not dropped."""

import random
from functools import cache

from . import calc, hall, second

SEED, HOW_MANY = 2027, 60


def cabinets():
    draw = random.Random(SEED)
    return [hall.cabinet(draw.randrange(20, 155, 5), draw.randrange(60, 96) / 100,
                         draw.choice((27, 32, 40, 45)), draw.randrange(1000, 2650, 50))
            for _ in range(HOW_MANY)]


@cache
def count():
    rows, stops, late = [], dict.fromkeys(hall.KEYS, 0), dict.fromkeys(hall.KEYS, 0)
    disagree, fit, under_total, through_chain = [], 0, 0, 0
    total_kw = len(hall.UNITS) * hall.REV7["ups"]
    for number, cab in enumerate(cabinets(), 1):
        study, other = calc.study(cab), second.solve(cab)
        if (study["cabinets"], study["sizes"]) != (other["cabinets"], other["sizes"]):
            disagree.append({"number": number, "cabinet": cab, "first": study["cabinets"],
                             "second": other["cabinets"]})
        rows.append({"number": number, "cabinet": cab, "cabinets": study["cabinets"],
                     "changed": study["changed"]})
        if not study["changed"]:
            fit += 1
            continue
        under_total += 48 * cab["kw"] <= total_kw
        through_chain += bool(study["chain_only"])
        for key in study["changed"]:
            stops[key] += 1
        for key in study["chain_only"]:
            late[key] += 1
    return {"tried": HOW_MANY, "fit": fit, "not_fit": HOW_MANY - fit, "under_total": under_total,
            "total_kw": total_kw, "agree": HOW_MANY - len(disagree), "disagree": disagree,
            "stops": stops, "only_chain": late, "through_chain": through_chain, "rows": rows}
