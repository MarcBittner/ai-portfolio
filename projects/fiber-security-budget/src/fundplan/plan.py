from functools import partial

import numpy as np

from .data import LIMIT, PROJECTS, RISKS, STAFF_PER_YEAR, YEARS
from .sim import RUNS, expected, losses

BY_ID = {p["id"]: p for p in PROJECTS}


def multipliers(done):
    m = {r["id"]: {"vuln": 1.0, "size": 1.0} for r in RISKS}
    for pid in done:
        for risk, factor, x in BY_ID[pid]["effects"]:
            m[risk][factor] *= x
    return m


def expected_total(done):
    m = multipliers(done)
    return sum(expected(r, m[r["id"]]["vuln"], m[r["id"]]["size"]) for r in RISKS)


def chain(pid, have):
    """The project with what must come first, in the order to do them."""
    out = []
    for need in BY_ID[pid]["needs"]:
        out += [x for x in chain(need, have) if x not in out]
    if pid not in have:
        out.append(pid)
    return out


def worth(pid, done):
    """Expected yearly loss removed per dollar, with what must come first."""
    c = chain(pid, done)
    return (expected_total(done) - expected_total(done + c)) / sum(BY_ID[x]["cost"] for x in c)


def proposed_order():
    order = []
    while len(order) < len(PROJECTS):
        open_ids = [p["id"] for p in PROJECTS if p["id"] not in order]
        best = max(open_ids, key=partial(worth, done=list(order)))
        order += chain(best, order)
    return order


PROPOSED = proposed_order()


def schedule(order, budget, leave_out):
    funded, years = [], []
    for y in range(YEARS):
        money, staff, this = budget, STAFF_PER_YEAR, []
        for pid in order:
            p = BY_ID[pid]
            if pid in funded or pid in leave_out or any(n not in funded for n in p["needs"]):
                continue
            if p["cost"] <= money and p["staff"] <= staff + 1e-9:
                money, staff = money - p["cost"], staff - p["staff"]
                funded.append(pid)
                this.append(pid)
        years.append({"year": y + 1, "projects": this, "spent": budget - money, "staff": round(STAFF_PER_YEAR - staff, 1)})
    return funded, years


def why_left_out(pid, funded, years, budget, leave_out):
    p = BY_ID[pid]
    if pid in leave_out:
        return "You left it out."
    missing = [BY_ID[n]["name"] for n in p["needs"] if n not in funded]
    if missing:
        return f"It needs “{missing[0]}” first, and that is not funded."
    if p["cost"] > budget:
        return f"It costs ${p['cost']:,}, more than a whole year's budget."
    most_money = max(budget - y["spent"] for y in years)
    if p["cost"] > most_money:
        return f"Not enough money: it costs ${p['cost']:,}, and no year has more than ${most_money:,} left."
    return f"Not enough people: it needs {p['staff']:g}, and no year has both the money and the people free."


def measure(done):
    m = multipliers(done)
    by_risk = {r["id"]: losses(r["id"], m[r["id"]]["vuln"], m[r["id"]]["size"]) for r in RISKS}
    return by_risk, sum(by_risk.values())


def summary(x):
    lo, hi, bad = np.percentile(x, [10, 90, 95])
    return {"mean": round(float(x.mean())), "low": round(float(lo)), "high": round(float(hi)), "bad": round(float(bad))}


CURVE_AT = [round(i * 250_000) for i in range(41)]


def curve(x):
    return [round(float((x > at).mean()), 4) for at in CURVE_AT]


def run(budget, order=None, leave_out=()):
    order = list(order or PROPOSED)
    funded, years = schedule(order, budget, set(leave_out))
    done, after = [], []
    for y in years:
        done = done + y["projects"]
        _, total = measure(done)
        after.append({"year": y["year"], **summary(total)})
    now_risk, now_total = measure([])
    left_risk, left_total = measure(funded)
    risks = [{"id": r["id"], "name": r["name"], "today": summary(now_risk[r["id"]])["mean"],
              "left": summary(left_risk[r["id"]])["mean"],
              "chance": round(float((left_risk[r["id"]] > 0).mean()), 3),
              "to_vp": bool(left_risk[r["id"]].mean() > LIMIT)} for r in RISKS]
    return {
        "budget": budget, "order": order, "proposed": order == PROPOSED, "leave_out": sorted(set(leave_out)),
        "runs": RUNS, "limit": LIMIT, "years": years, "funded": funded, "after": after,
        "out": [{"id": p, "why": why_left_out(p, funded, years, budget, set(leave_out))} for p in order if p not in funded],
        "today": summary(now_total), "left": summary(left_total), "risks": risks,
        "curve": {"at": CURVE_AT, "today": curve(now_total), "left": curve(left_total)},
    }
