"""Runs incidents through a roster, minute by minute. Work counts only while everyone needed is there."""
from datetime import timedelta

from .model import Move, Scenario
from .rules import WIND_DOWN, ZONES, Week

CALL_DELAY = 30
HORIZON_DAYS = 2


def replay(s: Scenario, moves: list[Move]) -> dict:
    w = Week(s)
    here, call = w.on_shift(moves, until=w.n + HORIZON_DAYS * 48)
    rows = []
    for inc in s.incidents:
        t0 = w.at(inc.day, inc.time, inc.city)
        if t0 < w.start:
            t0 = w.at(inc.day + 7, inc.time, inc.city)
        cache = {}

        def ready(minute, inc=inc, t0=t0, cache=cache):
            slot = w.slot(t0 + timedelta(minutes=minute))
            key = slot, minute >= CALL_DELAY
            if key not in cache:
                on = [w.people[i] for i in here[slot]]
                cache[key] = all(
                    any(p.team == role and (role != "network" or p.city == inc.city) for p in on)
                    or (role == "lead" and bool(call[slot]) and key[1]) for role in inc.needs)
            return cache[key]

        wait = fixed = None
        done = 0
        for minute in range(HORIZON_DAYS * 1440):
            if ready(minute):
                wait = minute if wait is None else wait
                done += 1
                if done == inc.minutes:
                    fixed = minute + 1
                    break
        end = t0 + timedelta(minutes=fixed) if fixed is not None else None
        show = next((i for i, (a, b) in enumerate(w.windows)
                     if s.events[i].city == inc.city and a <= t0 < b - WIND_DOWN), None)
        rows.append({
            "title": inc.title, "day": inc.day, "time": inc.time, "city": inc.city, "needs": inc.needs,
            "wait": wait, "dropped": fixed - wait - inc.minutes if fixed is not None else None,
            "fixed_pt": f"{end.astimezone(ZONES['Los Angeles']):%H:%M}" if end else None,
            "fixed_day": f"{end.astimezone(ZONES['Los Angeles']):%a}" if end else None,
            "idle": fixed - inc.minutes if fixed is not None else None,
            "event": s.events[show].name if show is not None else None,
            "before_end": None if show is None else bool(end and end <= w.windows[show][1] - WIND_DOWN),
        })
    shows = [r for r in rows if r["event"]]
    return {"rows": rows, "idle": sum(r["idle"] or 0 for r in rows),
            "never": sum(r["idle"] is None for r in rows),
            "dropped": sum(bool(r["dropped"]) for r in rows), "during": len(shows),
            "in_time": sum(r["before_end"] for r in shows)}
