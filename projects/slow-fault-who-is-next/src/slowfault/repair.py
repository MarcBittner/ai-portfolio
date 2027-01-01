"""When each repair may run, what it cuts, and whether it worked. A person approves every one."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .finder import Finding
from .forecast import Forecast, climbs, forecast
from .model import HOURS_PER_DAY, LIST, Observed

CHOICES = {"quiet": "In each customer's quiet hours", "now": "Right now", "saturday": "On Saturday for all"}
BUSY_SHARE = 0.85
RAISE_LIMIT = 106.0  # percent of today's limit: the largest step that needs no restart (made up)
FELL_BELOW = 0.6


@dataclass
class Proposal:
    customer: str
    forecast: Forecast
    when: int | None  # hour of the repair; None when refused
    refused: str | None
    open_cut: int
    raise_first: bool
    raise_buys_hours: float | None
    fails_before: bool


def usual_by_clock(obs: Observed, customer: str, values: np.ndarray, upto: int | None = None) -> np.ndarray:
    """Median weekday value for each hour of the day (UTC)."""
    upto = upto or values.size
    days = [d for d in range(upto // HOURS_PER_DAY) if obs.at(d * HOURS_PER_DAY).weekday() < 5][-14:]
    table = np.array([values[d * HOURS_PER_DAY : (d + 1) * HOURS_PER_DAY] for d in days])
    by_start = np.median(table, axis=0)
    return np.roll(by_start, obs.start.hour)


def quiet_and_busy(obs: Observed, customer: str) -> tuple[int, int, np.ndarray]:
    usual = usual_by_clock(obs, customer, obs.series(customer, "new_connections"))
    return int(usual.argmin()), int(usual.argmax()), usual


def next_clock(obs: Observed, after: int, clock: int) -> int:
    hour = after + 1
    while obs.at(hour).hour != clock:
        hour += 1
    return hour


def open_connections(obs: Observed, customer: str, change_hour: int, clock: int) -> int:
    """Healthy open connections at that hour of the day, from the list as it was before the change."""
    share = usual_by_clock(obs, customer, obs.series(customer, LIST), upto=max(change_hour, 7 * HOURS_PER_DAY))
    return int(round(float(share[clock]) / 100 * obs.list_limit, -3))


def repair_hour(obs: Observed, customer: str, choice: str) -> int:
    now = obs.hour(obs.now)
    quiet = quiet_and_busy(obs, customer)[0]
    if choice == "now":
        return now
    if choice == "saturday":
        saturday = now
        while obs.at(saturday).weekday() != 5:
            saturday += 1
        return next_clock(obs, saturday - obs.at(saturday).hour - 1, quiet)
    return next_clock(obs, now, quiet)


def check(obs: Observed, customer: str, hour: int, change_hour: int) -> str | None:
    """Why a repair may not run at this hour, or None. The server asks this before every repair."""
    _, _, usual = quiet_and_busy(obs, customer)
    clock = obs.at(hour).hour
    share = float(usual[clock] / usual.max())
    if share < BUSY_SHARE:
        return None
    cut = open_connections(obs, customer, change_hour, clock)
    level = "this customer's busiest hour" if share >= 0.98 else "close to this customer's busiest hour"
    return f"Refused: it is {level}, and {cut:,} open connections would be cut."


def recipients_not_failed(finding: Finding) -> dict[str, int]:
    cause = next(c for c in finding.candidates if c.change == finding.causes[0])
    return {c: h for c, h in cause.when.items() if c not in finding.failed}


def builds_up(obs: Observed, finding: Finding) -> bool:
    """A change that hit once has done its harm: nothing is left to forecast."""
    rest = recipients_not_failed(finding)
    votes = sum(climbs(obs, c, finding.measure, h) for c, h in rest.items())
    return bool(rest) and votes * 2 > len(rest)


def forecasts(obs: Observed, finding: Finding) -> list[Forecast]:
    """Only customers that got the named change and have not failed, earliest first."""
    if finding.verdict != "one" or finding.measure is None or not builds_up(obs, finding):
        return []
    out = [forecast(obs, c, finding.measure, h) for c, h in recipients_not_failed(finding).items()]
    return sorted(out, key=lambda f: (f.middle is None, f.middle or 0, f.customer))


def plan(obs: Observed, finding: Finding, ahead: list[Forecast], choice: str) -> list[Proposal]:
    if choice not in CHOICES:
        raise ValueError(f"unknown choice: {choice}")
    now = obs.hour(obs.now)
    changed = recipients_not_failed(finding) if ahead else {}
    out = []
    for f in ahead:
        when = repair_hour(obs, f.customer, choice)
        refused = check(obs, f.customer, when, changed[f.customer])
        middle = f.middle if f.middle is not None else float("inf")
        late = f.earliest is not None and f.earliest <= when
        raise_first, buys = False, None
        # only a list of connections has a limit that can be raised while it runs
        if choice == "quiet" and late and finding.measure == LIST:
            more = forecast(obs, f.customer, finding.measure, changed[f.customer], RAISE_LIMIT)
            if more.earliest is not None and more.earliest > when:
                raise_first = True
                buys = more.earliest - f.middle if f.middle is not None else None  # the cautious end
        fails = late and not raise_first if choice == "quiet" else middle < when
        cut = open_connections(obs, f.customer, changed[f.customer], obs.at(max(when, now)).hour)
        out.append(Proposal(f.customer, replace(f), None if refused else when, refused, cut, raise_first, buys, fails))
    return out


def fell(series: np.ndarray, hour: int) -> bool:
    """Did the line fall after the repair at this hour, and stay down?"""
    before = series[max(0, hour - HOURS_PER_DAY) : hour]
    after = series[hour + 1 : hour + 13]
    return bool(before.size and after.size and after.mean() < FELL_BELOW * before.mean())
