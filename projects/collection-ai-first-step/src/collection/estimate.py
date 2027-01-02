"""What the method knows about a brand, worked out from last season's record and nothing else."""

import math
import random
from datetime import date, timedelta
from statistics import mean, median, pstdev

from .engine import draws, simulate
from .model import ROLE_NAMES, STEPS, Params

ROLE_OF = {name: role for role, name in ROLE_NAMES.items()}


def _day(text, start):
    """Working days since the start of the season."""
    d = date.fromisoformat(text)
    weeks, extra = divmod((d - start).days, 7)
    return weeks * 5 + min(extra, 4)


def read(rows):
    first = min(date.fromisoformat(r["arrived"]) for r in rows)
    start = first - timedelta(days=first.weekday())
    out = []
    for r in rows:
        entry = dict(r, round=int(r["round"]), hours=float(r["hours"]) if r["hours"] else None,
                     role=ROLE_OF.get(r["who"].rsplit(" ", 1)[0]))
        for key in ("arrived", "begun", "left"):
            entry[key] = _day(r[key], start) if r[key] else None
        out.append(entry)
    return out


def recorded_waits(entries):
    """Days of waiting per step: from arrival to the day it was begun."""
    waits = {s: [] for s in STEPS}
    for e in entries:
        if e["step"] == "sample" and e["left"] is not None:
            waits["sample"].append(e["left"] - e["arrived"])
        elif e["begun"] is not None:
            waits[e["step"]].append(e["begun"] - e["arrived"])
    return {s: mean(v) if v else 0.0 for s, v in waits.items()}


def _peak_rate(entries, people):
    """Hours a person gets through in a day, seen in the busiest fortnights."""
    done = {}
    for e in entries:
        if e["hours"] and e["left"] is not None:
            done[e["left"]] = done.get(e["left"], 0.0) + e["hours"]
    if not done:
        return 6.0
    window = 10
    totals = sorted(sum(done.get(d + k, 0.0) for k in range(window)) for d in range(min(done), max(done) + 1))
    peak = totals[int(0.97 * (len(totals) - 1))]
    return min(7.5, max(1.0, peak / window / people))


def params_from_record(rows, deadline=55):
    entries = read(rows)
    names = {}
    for e in entries:
        if e["role"]:
            names.setdefault(e["role"], set()).add(e["who"])
    work = {}
    for step in STEPS:
        by_role = {}
        for e in entries:
            if e["step"] == step and e["round"] == 1 and e["role"] and e["hours"]:
                by_role.setdefault(e["role"], []).append(e["hours"])
        work[step] = {role: mean(v) for role, v in by_role.items()}

    ratios = [e["hours"] / work[e["step"]][e["role"]]
              for e in entries if e["round"] == 2 and e["role"] and e["hours"]]
    rework = min(1.0, max(0.2, mean(ratios))) if ratios else 0.5

    back = {}
    for gate in ("review", "fit"):
        styles = {e["style"] for e in entries if e["step"] == gate}
        gone = {e["style"] for e in entries if e["step"] == gate and e["sent_back"] == "yes"}
        back[gate] = len(gone) / len(styles) if styles else 0.0

    factory = [e["left"] - e["arrived"] for e in entries if e["step"] == "sample" and e["left"] is not None]
    logs = [math.log(h / work[e["step"]][e["role"]])
            for e in entries if e["round"] == 1 and e["role"] and (h := e["hours"])]
    first = {e["style"]: e["arrived"] for e in entries if e["step"] == "mood"}
    people = {role: (len(v), _peak_rate([e for e in entries if e["role"] == role], len(v)))
              for role, v in names.items()}
    p = Params(people=people, work=work, factory_days=median(factory) + 0.5 if factory else 0.0,
               factory_spread=0.2, back=back, rework=rework, arrivals=[first[s] for s in sorted(first)],
               noise=min(0.6, pstdev(logs)) if len(logs) > 1 else 0.0, deadline=deadline)
    return _fit_hours_per_day(p, recorded_waits(entries))


def _fit_hours_per_day(p, seen, rounds=8, plays=6):
    """Correct each role's hours a day until a replay of the season waits about as long as the record did."""
    rng = random.Random(0)
    plan = [draws(p, rng) for _ in range(plays)]
    for _ in range(rounds):
        results = [simulate(p, d) for d in plan]
        passes = {s: sum(len(d.back) for d in plan) for s in STEPS}
        replay = {s: sum(r.waits[s] for r in results) / passes[s] for s in STEPS}
        for role, (n, hpd) in list(p.people.items()):
            steps = [s for s in STEPS if role in p.work[s]]
            if not steps:
                continue
            # the step where this role puts in the most hours tells the most about its pace
            lead = max(steps, key=lambda s: p.work[s][role])
            factor = ((replay[lead] + 2.0) / (seen[lead] + 2.0)) ** 0.25
            p.people[role] = (n, min(7.5, max(1.0, hpd * min(1.15, max(0.87, factor)))))
    return p
