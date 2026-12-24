"""The next weeks of on-call, solved as a small integer program so that "no" means no rota exists."""

from datetime import date, timedelta

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_array

from .model import Person

SLOTS = ("fedramp_primary", "fedramp_secondary", "commercial_primary", "commercial_secondary")
# An empty slot outweighs any amount of unfairness; an empty primary outweighs an empty secondary.
EMPTY_COST = (10_000, 8_000, 9_000, 7_000)


def cleared_in(person: Person, week: date) -> bool:
    return person.cleared and (person.cleared_from is None or person.cleared_from <= week)


def away_in(person: Person, week: date) -> bool:
    end = week + timedelta(days=6)
    return any(first <= end and last >= week for first, last in person.leave)


def build(people: list[Person], start: date, weeks: int) -> dict:
    mondays = [start + timedelta(weeks=w) for w in range(weeks)]
    n, s = len(people), len(SLOTS)

    def x(p: int, w: int, k: int) -> int:
        return (p * weeks + w) * s + k

    n_x = n * weeks * s
    empty0 = n_x
    repeat0 = empty0 + weeks * s  # primary two weeks running
    row0 = repeat0 + n * weeks  # on call two weeks running
    top = row0 + n * weeks  # most shifts held by anyone
    bottom = top + 1  # fewest shifts held by anyone who is here at all
    total = bottom + 1

    cost, upper = np.zeros(total), np.ones(total)
    upper[top] = weeks
    cost[top] = 50
    upper[bottom] = weeks
    cost[bottom] = -10
    for w in range(weeks):
        for k in range(s):
            cost[empty0 + w * s + k] = EMPTY_COST[k]
    cost[repeat0:row0] = 20
    cost[row0:top] = 2
    for p, person in enumerate(people):
        for w, monday in enumerate(mondays):
            for k, slot in enumerate(SLOTS):
                if away_in(person, monday) or (slot.startswith("fedramp") and not cleared_in(person, monday)):
                    upper[x(p, w, k)] = 0
                else:
                    cost[x(p, w, k)] = 0.001 * (p + 1) * (w % 2 + 1)  # deterministic tie-break

    rows, columns, values, low, high = [], [], [], [], []

    def constrain(cols: dict[int, float], lo: float, hi: float) -> None:
        rows.extend([len(low)] * len(cols))
        columns.extend(cols)
        values.extend(cols.values())
        low.append(lo)
        high.append(hi)

    for w in range(weeks):
        for k in range(s):
            constrain({**{x(p, w, k): 1 for p in range(n)}, empty0 + w * s + k: 1}, 1, 1)
        for p in range(n):
            constrain({x(p, w, k): 1 for k in range(s)}, 0, 1)
    for p in range(n):
        mine = {x(p, w, k): 1 for w in range(weeks) for k in range(s)}
        constrain({**mine, top: -1}, -np.inf, 0)
        # Someone on leave for more than half the span does not set the floor for everyone else.
        if sum(away_in(people[p], monday) for monday in mondays) * 2 <= weeks:
            constrain({**mine, bottom: -1}, 0, np.inf)
        for w in range(weeks - 1):
            primaries = {x(p, v, k): 1 for v in (w, w + 1) for k in (0, 2)}
            constrain({**primaries, repeat0 + p * weeks + w: -1}, -np.inf, 1)
            on = {x(p, v, k): 1 for v in (w, w + 1) for k in range(s)}
            constrain({**on, row0 + p * weeks + w: -1}, -np.inf, 1)

    integrality = np.ones(total)
    matrix = csr_array((np.array(values, dtype=float), (rows, columns)), shape=(len(low), total))
    solved = milp(cost, constraints=LinearConstraint(matrix, low, high), integrality=integrality,
                  bounds=Bounds(np.zeros(total), upper), options={"time_limit": 4.0, "mip_rel_gap": 0})
    if solved.x is None:
        raise RuntimeError("No schedule was found in the time allowed. Plan fewer weeks.")

    on = {(p, w, k) for p in range(n) for w in range(weeks) for k in range(s) if solved.x[x(p, w, k)] > 0.5}
    plan, unfilled = [], []
    for w, monday in enumerate(mondays):
        slots: dict[str, str | None] = {slot: None for slot in SLOTS}
        for p, person in enumerate(people):
            for k, slot in enumerate(SLOTS):
                if (p, w, k) in on:
                    slots[slot] = person.name
        unfilled += [{"week": monday.isoformat(), "slot": slot} for slot, name in slots.items() if name is None]
        away = [q.name for q in people if away_in(q, monday)]
        cleared = [q.name for q in people if cleared_in(q, monday) and q.name not in away]
        plan.append({"week": monday.isoformat(), "slots": slots, "away": away, "cleared_available": cleared})

    back_to_back = [
        {"name": person.name, "week": mondays[w + 1].isoformat()}
        for person in people
        for w in range(weeks - 1)
        if all({plan[v]["slots"]["fedramp_primary"], plan[v]["slots"]["commercial_primary"]} & {person.name}
               for v in (w, w + 1))
    ]

    def count(name: str, prefix: str) -> int:
        return sum(1 for wk in plan for slot, held in wk["slots"].items() if held == name and slot.startswith(prefix))

    return {
        "weeks": plan,
        "proven": solved.status == 0,  # false: the best rota found before the time limit
        "unfilled": unfilled,
        "back_to_back": back_to_back,
        "shifts": {q.name: count(q.name, "") for q in people},
        "fedramp_shifts": {q.name: count(q.name, "fedramp") for q in people},
    }
