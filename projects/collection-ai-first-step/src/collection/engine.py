"""One collection run through the team's queues, by working day.

A person does one piece of work at a time, first come first served. A step that needs several people
is finished when each has done their own part. The factory takes its days and has no queue.
"""

import heapq
import math
from collections import deque
from dataclasses import dataclass

from .model import STEPS


@dataclass
class Draws:
    """The chance in one play, drawn before the run so that two choices meet the same chance."""

    noise: list
    back: list
    factory: list


@dataclass
class Result:
    finish: list
    # step -> days spent waiting, summed over every pass of every style
    waits: dict
    # step -> number of styles that are at that step when the buyers come
    stuck: dict
    # step -> hours of work
    hours: dict


def draws(p, rng):
    n = len(p.arrivals)

    def mult(sigma):
        return math.exp(rng.gauss(0.0, sigma) - sigma * sigma / 2) if sigma else 1.0

    noise = [{(s, r): mult(p.noise) for s in STEPS for r in (0, 1)} for _ in range(n)]
    back = [{g: rng.random() for g in ("review", "fit")} for _ in range(n)]
    factory = [[p.factory_days * mult(p.factory_spread), p.factory_days * mult(p.factory_spread)] for _ in range(n)]
    return Draws(noise, back, factory)


def finishing_day(t):
    return math.ceil(t - 1e-3)


def _path(back_review, back_fit):
    path = [("mood", 0), ("concept", 0), ("review", 0)]
    if back_review:
        path += [("concept", 1), ("review", 1)]
    path += [("tech", 0), ("sample", 0), ("fit", 0)]
    if back_fit:
        path += [("tech", 1), ("sample", 1), ("fit", 1)]
    path += [("pictures", 0), ("linesheet", 0)]
    return path


def simulate(p, d, deadline=None, log=None):
    deadline = p.deadline if deadline is None else deadline
    n = len(p.arrivals)
    free = {role: people for role, (people, _) in p.people.items()}
    waiting = {role: deque() for role in p.people}
    work = {s: list(p.work.get(s, {}).items()) for s in STEPS}
    back_review = p.back.get("review", 0)
    back_fit = p.back.get("fit", 0)
    paths = [_path(d.back[i]["review"] < back_review, d.back[i]["fit"] < back_fit) for i in range(n)]
    at = [0] * n
    open_parts = [0] * n
    longest = [0.0] * n
    ready_at = [0.0] * n
    started = [None] * n
    finish = [0.0] * n
    waits = dict.fromkeys(STEPS, 0.0)
    stuck = dict.fromkeys(STEPS, 0)
    hours_by_step = dict.fromkeys(STEPS, 0.0)
    events = []
    seq = 0

    for i in range(n):
        heapq.heappush(events, (p.arrivals[i] + i * 1e-6, i, 0, i, None, None))
    seq = n

    def close(i, now):
        """The style leaves its step and enters the next."""
        name, _ = paths[i][at[i]]
        if ready_at[i] <= deadline + 1e-3 < now:
            stuck[name] += 1
        at[i] += 1

    def enter(i, now):
        nonlocal seq
        while True:
            if at[i] == len(paths[i]):
                finish[i] = now
                return
            name, round_ = paths[i][at[i]]
            ready_at[i] = now
            started[i] = None
            longest[i] = 0.0
            if name == "sample":
                days = d.factory[i][round_]
                waits[name] += days
                if log is not None:
                    log.append((i, name, round_, "factory", 0.0, now, now, now + days))
                seq += 1
                heapq.heappush(events, (now + days, seq, 1, i, None, None))
                return
            parts = work[name]
            if not parts:
                close(i, now)
                continue
            mult = d.noise[i][(name, round_)] * (p.rework if round_ else 1.0)
            open_parts[i] = len(parts)
            for role, hours in parts:
                job = (i, role, hours * mult, now)
                hours_by_step[name] += hours * mult
                if free[role]:
                    begin(job, now)
                else:
                    waiting[role].append(job)
            return

    def begin(job, now):
        nonlocal seq
        i, role, hours, arrived = job
        free[role] -= 1
        days = hours / p.people[role][1]
        longest[i] = max(longest[i], days)
        if log is not None:
            name, round_ = paths[i][at[i]]
            log.append((i, name, round_, role, hours, arrived, now, now + days))
        seq += 1
        heapq.heappush(events, (now + days, seq, 2, i, role, None))

    while events:
        now, _, kind, i, role, _ = heapq.heappop(events)
        if kind == 0:
            enter(i, now)
        elif kind == 1:
            close(i, now)
            enter(i, now)
        else:
            free[role] += 1
            if waiting[role]:
                begin(waiting[role].popleft(), now)
            open_parts[i] -= 1
            if not open_parts[i]:
                name = paths[i][at[i]][0]
                waits[name] += max(0.0, now - ready_at[i] - longest[i])
                close(i, now)
                enter(i, now)
    return Result(finish, waits, stuck, hours_by_step)
