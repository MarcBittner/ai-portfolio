"""Kaplan-Meier estimate with the Greenwood variance, for cases some of which are still open.

An observation is (days, happened). happened False means watched that long and not yet.
"""


def curve(obs):
    """Steps of the curve as (day, share not yet happened, Greenwood variance)."""
    ordered = sorted(obs, key=lambda o: (o[0], not o[1]))
    at_risk, share, total, i, out = len(ordered), 1.0, 0.0, 0, []
    while i < len(ordered):
        day, events, leaving = ordered[i][0], 0, 0
        while i < len(ordered) and ordered[i][0] == day:
            events += ordered[i][1]
            leaving += 1
            i += 1
        if events:
            share *= 1 - events / at_risk
            if at_risk > events:
                total += events / (at_risk * (at_risk - events))
            out.append((day, share, share * share * total))
        at_risk -= leaving
    return out


def survival(obs, at):
    """(share not yet happened after `at` days, its variance)."""
    share, variance = 1.0, 0.0
    for day, s, v in curve(obs):
        if day > at:
            break
        share, variance = s, v
    return share, variance


def median(obs):
    """First day by which half have happened, or None when not reached yet."""
    return next((day for day, share, _ in curve(obs) if share <= 0.5), None)


def restricted_mean(obs, limit):
    """Mean days up to `limit`: the area under the curve."""
    area, last, share = 0.0, 0.0, 1.0
    for day, s, _ in curve(obs):
        if day >= limit:
            break
        area += share * (day - last)
        last, share = day, s
    return area + share * (limit - last)
