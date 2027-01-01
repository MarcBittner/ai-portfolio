"""The written rule and the figures of one group. Fixed before the count was run.

Start: the 90 percent interval of the change in the share shipped by day 14 lies wholly above
minus 5 points, and that of the change in the share sent back lies wholly below plus 3 points.
Hold: either interval lies wholly on the wrong side of its limit.
Otherwise: too few cases to tell, which is never a start. Cost plays no part.
"""

from formstart.data import GROUPS, STEPS
from formstart.km import median, restricted_mean, survival

Z90 = 1.6448536269514722
DAY = 14
SHIP_LIMIT = 0.05
BACK_LIMIT = 0.03
MIN_WATCHED = 30
NEVER = 10_000  # a cancelled or finished case stays in the count and is never censored early
STEP_WINDOW = 30

WAGE = 22.50  # dollars an hour, occupation 43-6013
OVERHEAD = 0.35  # made up
FORM_PRICE = 1.10  # dollars for one form read, made up
PER_MINUTE = WAGE * (1 + OVERHEAD) / 60
DONE = ("nothing", "training", "income")


def ship_observations(cases):
    return [(c.shipped, True) if c.shipped is not None
            else (NEVER if c.cancelled is not None else c.watched, False) for c in cases]


def back_observations(cases):
    return [(c.sent_back, True) if c.sent_back is not None
            else (NEVER if c.cancelled is not None or c.shipped is not None else c.watched, False) for c in cases]


def pilot_of(pilot, group, done):
    """The pilot cases worked the way this group would work from Monday."""
    cases = [c for c in pilot if c.group == group]
    if group == "free":
        return [c for c in cases if c.income_checked == (done == "income")]
    return cases


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def figures(cases, ai):
    ship = ship_observations(cases)
    left, ship_var = survival(ship, DAY)
    not_back, back_var = survival(back_observations(cases), DAY)
    back = 1 - not_back
    minutes = sum(_mean([c.minutes[i] for c in cases if c.minutes[i] is not None]) for i in range(5))
    minutes += back * _mean([c.minutes[5] for c in cases if c.sent_back is not None])
    return {
        "cases": len(cases),
        "watched": sum(c.watched >= DAY for c in cases),
        "shipped_by_day": 1 - left,
        "shipped_var": ship_var,
        "median_days": median(ship),
        "open": sum(c.shipped is None and c.cancelled is None for c in cases),
        "sent_back": back,
        "sent_back_var": back_var,
        "cost": minutes * PER_MINUTE + (FORM_PRICE if ai else 0.0),
    }


def interval(a, b, key, var):
    change = b[key] - a[key]
    half = Z90 * (a[var] + b[var]) ** 0.5
    return change, change - half, change + half


def answer(today, pilot):
    """('start' | 'hold' | 'tell', the checks that failed)."""
    if min(today["watched"], pilot["watched"]) < MIN_WATCHED:
        return "tell", []
    _, ship_low, ship_high = interval(today, pilot, "shipped_by_day", "shipped_var")
    _, back_low, back_high = interval(today, pilot, "sent_back", "sent_back_var")
    worse = [name for name, bad in (("later", ship_high < -SHIP_LIMIT), ("sent_back", back_low > BACK_LIMIT)) if bad]
    if worse:
        return "hold", worse
    return ("start" if ship_low > -SHIP_LIMIT and back_high < BACK_LIMIT else "tell"), []


def measure(today, pilot, group, done):
    before = figures([c for c in today if c.group == group], ai=False)
    after = figures(pilot_of(pilot, group, done), ai=True)
    verdict, worse = answer(before, after)
    return {"group": group, "today": before, "pilot": after, "answer": verdict, "worse": worse}


def decide(today, pilot, done="nothing"):
    return {g: measure(today, pilot, g, done)["answer"] for g in GROUPS}


def steps(cases):
    """Average days spent in each step, over up to 30 days, open cases included."""
    out = []
    for before, step in zip(STEPS, STEPS[1:], strict=False):
        obs = []
        for c in cases:
            start = 0.0 if before == "received" else getattr(c, before)
            if start is None:
                continue
            end = getattr(c, step)
            if end is not None:
                obs.append((end - start, True))
            else:
                last = c.watched if c.cancelled is None else c.cancelled
                obs.append((max(0.0, last - start), False))
        out.append((step, restricted_mean(obs, STEP_WINDOW)))
    return out
