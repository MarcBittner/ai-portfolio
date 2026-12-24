"""Books each open test on a person, a controller and, for a flight, a vehicle."""
from bisect import bisect_left
from dataclasses import dataclass
from datetime import datetime, timedelta

ORDER = {"update": 0, "flight": 1, "app": 2}
STEP = 15
DAY = 1440
ALONE = "unattended"


@dataclass(frozen=True)
class Job:
    case: str
    config: str
    start: datetime
    end: datetime
    who: str
    unit: str


def minutes_of(case):
    return -(-case.minutes // STEP) * STEP


def book(rel, cells):
    """One greedy pass can strand a test that another order would place, so four orders are tried and the best plan is kept.
    Returns the jobs and the cells that found no place before the deadline."""
    best = None
    # A very long list is planned once. Four orders would take seconds and change little.
    for order in range(4 if len(cells) <= 250 else 1):
        jobs, left = _pass(rel, cells, order)
        score = len(left), max((j.end for j in jobs), default=rel.now)
        if best is None or score < best[0]:
            best = score, jobs, left
        if not left:
            break
    return best[1], best[2]


def _pass(rel, cells, order):
    """At each moment the most urgent test that has everyone and everything it needs starts.
    Times are minutes since the first midnight."""
    zero = rel.now.replace(hour=0, minute=0)

    def minute(t):
        return int((t - zero).total_seconds() // 60)

    now, until = minute(rel.now), minute(rel.go)
    begin = -(-minute(rel.ready) // STEP) * STEP
    free = {k: [now] * n for k, n in rel.units.items()}
    for k in rel.borrowed:
        free.setdefault(k, []).append(max(now, minute(rel.can_borrow[k]["ready"])))
    hands = dict.fromkeys(rel.people, now)
    pilots = {p for p, role in rel.people.items() if role == "pilot"}

    load = {}
    for c in cells:
        u = rel.configs[c.config]["controller"]
        load[u] = load.get(u, 0) + minutes_of(rel.cases[c.case])
    press = {u: t / max(1, len(free.get(u, []))) for u, t in load.items()}

    def urgency(c):
        case, unit = rel.cases[c.case], rel.configs[c.config]["controller"]
        risk = case.area != "update" and not case.safety
        keys = ((risk, -press[unit]), (-press[unit], risk), (case.area != "flight", risk, -press[unit]), (-press[unit], -case.minutes))
        return case.automated, *keys[order], ORDER[case.area], -case.minutes

    waiting = []
    for c in sorted(cells, key=urgency):
        case, cfg = rel.cases[c.case], rel.configs[c.config]
        kind = "alone" if case.automated else "flight" if case.area == "flight" else "ground"
        waiting.append((c, kind, minutes_of(case), cfg["controller"], cfg["vehicle"]))

    marks = sorted({begin, *(d + m for d in range(0, until, DAY) for m in (rel.work[0], rel.fly[0]) if d + m > begin),
                    *(x for v in free.values() for x in v if x > begin)})
    jobs, at = [], 0
    while waiting and at < len(marks) and marks[at] < until:
        t, at = marks[at], at + 1
        idle = {u: [i for i, x in enumerate(v) if x <= t] for u, v in free.items()}
        # A bench tester is taken before a pilot, because only a pilot can fly.
        ground = sorted((p for p, x in hands.items() if x <= t), key=lambda p: p in pilots)
        clock, midnight = t % DAY, t - t % DAY
        fly = max(rel.work[0], rel.fly[0]), min(rel.work[1], rel.fly[1])
        last = {"alone": until, "ground": min(until, midnight + rel.work[1]) if rel.work[0] <= clock else 0,
                "flight": min(until, midnight + fly[1]) if fly[0] <= clock else 0}
        rest = []
        for item in waiting:
            c, kind, length, unit, craft = item
            end = t + length
            if end > last[kind] or not idle.get(unit) or (kind != "alone" and not ground) or (kind == "flight" and not idle.get(craft)):
                rest.append(item)
                continue
            who = ALONE
            if kind != "alone":
                who = next((p for p in ground if p in pilots), None) if kind == "flight" else ground[0]
                if who is None:
                    rest.append(item)
                    continue
                ground.remove(who)
                hands[who] = end
            n = idle[unit].pop(0)
            free[unit][n] = end
            if kind == "flight":
                free[craft][idle[craft].pop(0)] = end
            spot = bisect_left(marks, end, at)
            if spot == len(marks) or marks[spot] != end:
                marks.insert(spot, end)
            jobs.append(Job(c.case, c.config, zero + timedelta(minutes=t), zero + timedelta(minutes=end), who, f"{unit} no. {n + 1}" if len(free[unit]) > 1 else unit))
        waiting = rest
    return jobs, [w[0] for w in waiting]
