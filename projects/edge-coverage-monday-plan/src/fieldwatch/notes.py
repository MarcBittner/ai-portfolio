"""The two texts a manager sends on Monday: one to the team, one for each customer whose promise is broken."""
from __future__ import annotations

import math
from datetime import timedelta

from .faults import Fault
from .log import Log
from .plan import WEEK, Plan

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def week_time(hour: float) -> str:
    """Hour 0 is Monday 08:00."""
    if hour >= WEEK:
        return "not this week"
    at = int(hour) + 8
    return f"{DAYS[at // 24 % 7]} {at % 24:02d}:00"


def _date(log: Log, hour: int) -> str:
    at = log.start + timedelta(hours=hour)
    return f"{at.day} {at:%B %H:00} UTC"


def days(n: float) -> str:
    return "half a day" if n == 0.5 else f"{n:g} day{'' if n == 1 else 's'}"


def percent(share: float) -> str:
    """Rounded down, so that 92.97 never reads as a kept promise of 93."""
    return f"{math.floor(share * 10 + 1e-6) / 10:.1f}%"


def team_note(plan: Plan, faults: list[Fault]) -> str:
    by_id = {f.id: f for f in faults}
    out = ["This week (all times UTC)", ""]
    for name, work in plan.work.items():
        if work:
            out.append(f"{name}:")
            out += [f"  {i}. {by_id[w.fault].title} ({', '.join(sorted(by_id[w.fault].sites))}). {by_id[w.fault].fix}. "
                    f"Work: {days(w.days)}. Sites back: {week_time(w.back)}." for i, w in enumerate(work, 1)]
    if plan.stopped:
        out += ["", "What gives way:"] + [f"  {name}: {days(d)} less." for name, d in plan.stopped.items()]
    if plan.at_risk:
        out += ["", "Has a date and nobody to do it:"] + [f"  {name}: {days(d)} missing." for name, d in plan.at_risk.items()]
    if plan.left:
        out += ["", "Not fixed this week:"] + [f"  {by_id[i].title} ({', '.join(sorted(by_id[i].sites))}): {why}." for i, why in plan.left.items()]
    return "\n".join(out)


def customer_notes(log: Log, plan: Plan, faults: list[Fault], target: float) -> dict[str, str]:
    back = {w.fault: w.back for work in plan.work.values() for w in work}
    out = {}
    for name, c in plan.customers.items():
        if not c.broken:
            continue
        lines = [f"Over last week and this week your cameras will have been watched {percent(c.watched)} of the time. We promised {target:g}%.",
                 "All times are UTC.", ""]
        for f in faults:
            for site, hit in sorted(f.sites.items()):
                if log.sites[site].customer != name:
                    continue
                end = back.get(f.id, WEEK)
                if hit.starts >= end:
                    continue
                since = week_time(hit.starts) if hit.starts > 0 else _date(log, hit.since)
                share = "are not watched" if hit.lost > 0.95 else f"lose {hit.lost:.0%} of their time"
                until = f"until {week_time(end)}" if end < WEEK else "and we have no date for the repair yet"
                lines.append(f"{site}: {log.sites[site].cams} cameras {share} from {since} {until}.")
        lines += ["", "Please do not read a quiet report from these hours as a safe shift."]
        out[name] = "\n".join(lines)
    return out
