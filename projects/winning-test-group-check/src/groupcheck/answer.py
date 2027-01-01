"""The four lines sent to the product lead and the chief executive."""

from datetime import date, timedelta

from groupcheck.check import PEOPLE, YEAR

FIRST_OPENING = date(2026, 11, 23)  # made up, like the test
RESTART = date(2027, 1, 4)


def day(d):
    return f"{d.day} {d:%b %Y}"


def span(group):
    """The loss as a range: a group picked because it looked bad usually looks worse than it is."""
    if group["low"] is None:
        return "with too few trials to give a range"
    return f"with a change in trial starts between {group['low']:+.0%} and {group['high']:+.0%}"


def _list(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def four_lines(result):
    total, groups = result["total"], result["groups"]
    if not total["split_ok"]:
        return [result["headline"]]
    by = {v: [g for g in groups if g["verdict"] == v] for v in ("release", "stop", "wait", "nofit")}
    won = (
        "What won" if total["low"] is not None and total["low"] > 0 else "What was tested"
    ) + (
        ": a short sleep story before the price page. New users who start the free trial within seven days: "
        f"{total['old_rate']:.1%} to {total['new_rate']:.1%} ({total['change']:+.1%}, "
        f"between {total['low']:+.1%} and {total['high']:+.1%})."
    )
    held = by["stop"] + by["wait"] + by["nofit"]
    if not by["release"]:
        released = "Released to: nobody."
    elif not held:
        released = "Released to: all new users."
    else:
        others = _list([PEOPLE[g["key"][1]] for g in held])
        released = f"Released to: new users, except {others}."
    left = (
        "Left out: "
        + "; ".join(f"{PEOPLE[g['key'][1]]}, {span(g)}" for g in by["stop"])
        + ". They keep the old version."
        if by["stop"]
        else "Left out for harm: nobody."
    )
    runs = [g for g in by["wait"] if g["days_more"] is not None and g["days_more"] <= YEAR]
    endless = [g for g in by["wait"] if g not in runs]
    parts = []
    for days in sorted({g["days_more"] for g in runs}):
        last = RESTART + timedelta(days=days - 1)
        who = _list([PEOPLE[g["key"][1]] for g in runs if g["days_more"] == days])
        parts.append(
            f"{who}, new users from {day(RESTART)} to {day(last)}, "
            f"trials counted until {day(last + timedelta(days=7))}"
        )
    if endless:
        parts.append(f"no end date in reach for {_list([PEOPLE[g['key'][1]] for g in endless])}")
    if by["nofit"]:
        parts.append(f"counts to be checked for {_list([PEOPLE[g['key'][1]] for g in by['nofit']])}")
    running = "Still testing: " + "; ".join(parts) + "." if parts else "Still testing: nothing."
    return [won, released, left, running]
