"""Chooses a day and an engineer for each change, then checks and explains the choice."""
import threading
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_array

from .model import HORIZON, Change, Week, allowance, closed, due, due_index, fmt, num, spent, usable

NEVER_DONE = 1.5     # a change that is not placed at all costs half as much again as one that is late
PER_DAY_LATE = 0.02  # share of the points added for each day after the date
EARLIER = 0.01       # points per day of waiting, so that equal plans pick the earlier day
SPARE_WORK = 1       # points for doing work now that is due after the two weeks
SAME_PERSON = 1e-4   # among equal plans the first engineer listed, so that people do not swap work for no reason
SOLVER_SECONDS = 4
_one_at_a_time = threading.Lock()  # the machine is small and each solve wants a whole core

Placed = dict[str, tuple[int, str]]


@dataclass
class Result:
    placed: Placed
    proven: bool


def cost_of(week: Week, c: Change, day: int | None) -> float:
    due_day = due_index(week, c)
    if due_day is None or due_day >= HORIZON:
        return (c.prevents if due_day is None else SPARE_WORK) if day is None else EARLIER * day
    points = getattr(week.points, c.rank)
    if day is None:
        return points * NEVER_DONE
    late = max(0, day - max(due_day, -1))
    return EARLIER * day + (points * (1 + PER_DAY_LATE * late) if late else 0)


def cost(week: Week, placed: Placed) -> float:
    return sum(cost_of(week, c, placed[c.id][0] if c.id in placed else None) for c in week.changes)


def solve(week: Week, on_time: str | None = None) -> Result:
    """The plan that loses the fewest points. With on_time, the best one that keeps that change's date."""
    x, y = {}, {}
    opened = {c.id: [d for d in range(HORIZON) if not closed(week, c.id, d)] for c in week.clients}
    free = {(c.id, d): usable(week, c.id, d) if c.planned_counts else float("inf")
            for c in week.clients for d in range(HORIZON)}
    price = []
    for row, c in enumerate(week.changes):
        for n, e in enumerate(week.engineers):
            if c.client not in e.access:
                continue
            for d in opened[c.client]:
                gain = cost_of(week, c, d) - cost_of(week, c, None)
                if gain < 0 and c.hours <= e.hours[d // 7] and c.downtime <= free[c.client, d]:
                    x[c.id, e.id, d] = len(price)
                    price.append(gain + SAME_PERSON * n * (1 + row / 10))
    if not x:
        return Result({}, True)
    for (cid, eid, d) in list(x):
        key = (eid, week.change(cid).client, d)
        if key not in y:
            y[key] = len(price)
            price.append(0)
    joint = {}
    for (cid, _, d) in list(x):
        c = week.change(cid)
        if c.shares_restart and week.client(c.client).planned_counts and (c.client, d) not in joint:
            joint[c.client, d] = len(price)
            price.append(0)

    rows, high = [], []

    def limit(terms: dict[int, float], at_most: float):
        rows.append(terms)
        high.append(at_most)

    once, hours, one_client = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    together, minutes = defaultdict(dict), defaultdict(dict)
    for (cid, eid, d), i in x.items():
        c = week.change(cid)
        once[cid][i] = 1
        hours[eid, d // 7][i] = c.hours
        limit({i: 1, y[eid, c.client, d]: -1}, 0)
        if (c.client, d) in joint and c.shares_restart:
            together[cid, d][i] = c.downtime
            together[cid, d][joint[c.client, d]] = -1
        elif week.client(c.client).planned_counts:
            minutes[c.client, d][i] = c.downtime
    for (client, d), i in joint.items():
        minutes[client, d][i] = 1
    for (eid, _, d), i in y.items():
        one_client[eid, d][i] = 1
    for terms in once.values():
        limit(terms, 1)
    if on_time:
        last = due_index(week, week.change(on_time))
        limit({i: -1 for (cid, _, d), i in x.items() if cid == on_time and d <= last} or {0: 0}, -1)
    for terms in one_client.values():
        limit(terms, 1)
    for terms in together.values():
        limit(terms, 0)
    for (eid, w), terms in hours.items():
        limit(terms, next(e for e in week.engineers if e.id == eid).hours[w])
    for c in week.clients:
        so_far = {}
        for d in range(HORIZON):
            if minutes.get((c.id, d)):
                so_far = {**so_far, **minutes[c.id, d]}
                limit(so_far, free[c.id, d])

    n = len(price)
    whole = np.ones(n)
    whole[list(joint.values())] = 0
    upper = np.ones(n)
    upper[list(joint.values())] = np.inf
    data = [(v, r, i) for r, terms in enumerate(rows) for i, v in terms.items()]
    vals, rr, ii = zip(*data, strict=True)
    a = csr_array((vals, (rr, ii)), shape=(len(rows), n))
    with _one_at_a_time:
        got = milp(np.array(price), integrality=whole, bounds=Bounds(0, upper),
                   constraints=LinearConstraint(a, -np.inf, np.array(high)),
                   options={"time_limit": SOLVER_SECONDS, "mip_rel_gap": 0})
    if got.x is None:
        return Result({}, got.status == 2)  # 2: proven impossible, which only on_time can cause
    return Result({cid: (d, eid) for (cid, eid, d), i in x.items() if got.x[i] > 0.5}, got.status == 0)


def planned_minutes(week: Week, placed: Placed, client: str, day: int) -> float:
    if not week.client(client).planned_counts:
        return 0
    todays = [c for c in week.changes if c.client == client and c.id in placed and placed[c.id][0] == day]
    return (sum(c.downtime for c in todays if not c.shares_restart)
            + max((c.downtime for c in todays if c.shares_restart), default=0))


def broken_rules(week: Week, placed: Placed) -> list[str]:
    """The rules read straight from the week, with no use of the solver."""
    out, load, where = [], defaultdict(float), defaultdict(set)
    people = {e.id: e for e in week.engineers}
    for cid, (d, eid) in placed.items():
        c = week.change(cid)
        if why := closed(week, c.client, d):
            out.append(f"{c.title}: {why} on {fmt(week.day(d))}")
        if c.client not in people[eid].access:
            out.append(f"{c.title}: no access")
        load[eid, d // 7] += c.hours
        where[eid, d].add(c.client)
    out += [f"{people[e].name}: too many hours" for (e, w), h in load.items() if h > people[e].hours[w] + 1e-6]
    out += [f"{people[e].name}: two clients in one day" for (e, _), clients in where.items() if len(clients) > 1]
    for client in week.clients:
        used = 0.0
        for d in range(HORIZON):
            today = planned_minutes(week, placed, client.id, d)
            used += today
            if today and used > usable(week, client.id, d) + 1e-6:
                out.append(f"{client.name}: over budget on {fmt(week.day(d))}")
    return out


def why_not(week: Week, placed: Placed, c: Change, d: int) -> tuple[str, str]:
    """The first rule that keeps change c off day d while the rest of the plan stands."""
    client = week.client(c.client)
    rest = {k: v for k, v in placed.items() if k != c.id}
    if why := closed(week, c.client, d):
        return why, {"freeze": "change freeze", "no window": "no change window",
                     "notice": f"client needs {client.notice_days} days' notice"}[why]
    able = [e for e in week.engineers if c.client in e.access]
    if not able:
        return "access", "nobody has access"
    trial = {**rest, c.id: (d, able[0].id)}
    if client.planned_counts:
        before = after = 0.0
        for t in range(HORIZON):
            today = planned_minutes(week, trial, client.id, t)
            before += planned_minutes(week, rest, client.id, t)
            after += today
            left = usable(week, client.id, t)
            if t >= d and today and after > left + 1e-6:
                text = f"{num(after - before)} min needed, {num(max(0, left - before))} left"
                text += " after the reserve" if client.reserve_pct else ""
                return "budget", text + (f" on {fmt(week.day(t))}" if t > d else "")
    free = []
    for e in able:
        mine = [(week.change(k), v[0]) for k, v in rest.items() if v[1] == e.id]
        left = e.hours[d // 7] - sum(x.hours for x, day in mine if day // 7 == d // 7)
        away = any(x.client != c.client and day == d for x, day in mine)
        if not away and left >= c.hours - 1e-6:
            return "", "possible"
        free.append(f"{e.name} " + ("is with another client" if away else f"has {num(left)} h left, {num(c.hours)} h needed"))
    return "people", "; ".join(free)


def report(week: Week, result: Result | None = None) -> dict:
    result = result or solve(week)
    placed = result.placed
    names = {e.id: e.name for e in week.engineers}
    changes = []
    for c in week.changes:
        when, i = due(week, c), due_index(week, c)
        day, eid = placed.get(c.id, (None, None))
        in_scope = i is not None and i < HORIZON
        state = (("late" if in_scope and day > i else "planned") if day is not None
                 else "missed" if in_scope else "can wait")
        last = -1 if i is None else min(i, HORIZON - 1)
        days = []
        if state in ("late", "missed"):
            for d in range(last + 1):
                why, text = why_not(week, placed, c, d)
                days.append({"label": fmt(week.day(d)), "why": why, "text": text})
        changes.append({"id": c.id, "client": c.client, "title": c.title, "rank": c.rank, "state": state,
                        "day": day, "engineer": names.get(eid), "downtime": c.downtime, "hours": c.hours,
                        "due": when and when.isoformat(), "due_label": when and fmt(when), "due_index": i,
                        "day_label": None if day is None else fmt(week.day(day)), "days": days,
                        "points": round(cost_of(week, c, day), 1) if state in ("late", "missed") else 0})
    clients = []
    for c in week.clients:
        used, row = 0.0, []
        for d in range(HORIZON):
            today = planned_minutes(week, placed, c.id, d)
            used += today
            row.append({"closed": closed(week, c.id, d), "planned": round(today, 1),
                        "left": round(allowance(c.slo) - spent(week, c.id, d) - used, 1)})
        clients.append({"id": c.id, "name": c.name, "slo": c.slo, "allowance": round(allowance(c.slo), 1),
                        "spent": round(spent(week, c.id, 0), 1), "counts": c.planned_counts,
                        "reserve": round(allowance(c.slo) * c.reserve_pct / 100, 1), "days": row})
    people = [{"id": e.id, "name": e.name, "hours": e.hours,
               "used": [round(sum(week.change(k).hours for k, (d, who) in placed.items() if who == e.id and d // 7 == w), 1)
                        for w in (0, 1)]} for e in week.engineers]
    missing = [c for c in changes if c["state"] in ("late", "missed")]
    return {"days": [fmt(week.day(d)) for d in range(HORIZON)], "changes": changes, "clients": clients,
            "people": people, "proven": result.proven, "broken": broken_rules(week, placed),
            "points": round(sum(c["points"] for c in missing), 1),
            "in_scope": sum(c["due_index"] is not None and c["due_index"] < HORIZON for c in changes),
            "off_date": len(missing)}
