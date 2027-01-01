"""Move next month's ad money from one brand and channel to another.

The row that receives uses the return of the next dollar (the half-again test). The row that gives
uses its average return (the switch-off test): the last dollars taken away brought less than that,
so the loss is not understated.
"""

TESTED_EXTRA = 0.5


class NoForecast(Exception):
    pass


def limit(rows, frm, to):
    for key in (frm, to):
        if rows[key]["avg"] is None:
            raise NoForecast(f"{rows[key]['name']} has no regional test, so it keeps its money.")
    if frm == to:
        raise NoForecast("Choose two different rows.")
    extra = TESTED_EXTRA * rows[to]["spend"]
    if extra <= rows[frm]["spend"]:
        return extra, (f"The slider stops at half as much again for {rows[to]['name']}: "
                       "not tested above this.")
    return rows[frm]["spend"], f"The slider stops at all that {rows[frm]['name']} spends today."


def move(rows, frm, to, dollars):
    top, reason = limit(rows, frm, to)
    dollars = min(dollars, top)
    give, take = rows[frm], rows[to]
    months = range(min(len(give["curve"]), len(take["curve"])))
    lost, gained = give["avg"], take["next"]

    def change(gain, loss):
        return [dollars * (gain * take["curve"][m] - loss * give["curve"][m]) for m in months]

    diff = change(gained.point, lost.point)
    low, high = change(gained.low, lost.high), change(gained.high, lost.low)
    now = [give["avg"].point * give["spend"] * give["curve"][m]
           + take["avg"].point * take["spend"] * take["curve"][m]
           - give["spend"] - take["spend"] for m in months]
    return {
        "dollars": dollars, "limit": top, "limit_reason": reason,
        "year": {"point": diff[-1], "low": low[-1], "high": high[-1]},
        "cash_gap": min(0, *diff[:3]),
        "cash_gap_month": min(range(len(diff[:3])), key=diff.__getitem__) + 1,
        "diff": diff,
        "now": now,
        "after": [n + d for n, d in zip(now, diff)],
        "after_low": [n + d for n, d in zip(now, low)],
        "after_high": [n + d for n, d in zip(now, high)],
    }
