"""Works the roadmap day by day.

One person works on one step at a time and always takes the highest item on the list that is ready for them. The steps of
an item run in order, and the next step starts the day after the last one ends.
"""
import zlib
from functools import lru_cache

import numpy as np

from .plan import Item, Plan, is_check

REPLAYS = 240
ENOUGH = 5
AFTER = 3  # weeks looked at beyond the last freeze


def horizon(plan: Plan) -> int:
    return (plan.freezes[1] + AFTER) * 5


def measured(plan: Plan, kind: str, ai: bool) -> np.ndarray:
    """Actual days divided by planned days for every finished step of this kind, smallest first."""
    return np.array(sorted(d.actual / d.planned for d in plan.history if d.step == kind and d.ai == ai))


def overruns(plan: Plan, kind: str, ai: bool) -> np.ndarray:
    """The overruns to draw from. With too few finished steps AI keeps the pace of work by hand. Still too few: as planned."""
    own, by_hand = measured(plan, kind, ai), measured(plan, kind, False)
    if len(own) >= ENOUGH:
        return own
    if len(by_hand) >= ENOUGH:
        return by_hand
    both = np.sort(np.concatenate([own, measured(plan, kind, not ai)]))
    return both if len(both) >= ENOUGH else np.ones(1)


@lru_cache(maxsize=2000)
def luck(item: str, kind: str) -> np.ndarray:
    """The same luck for the same step in every plan, so two plans differ only by what was changed."""
    rng = np.random.default_rng(zlib.crc32(f"{item}|{kind}".encode()))
    return (rng.permutation(REPLAYS) + 0.5) / REPLAYS


def work_order(plan: Plan) -> list[tuple[int, Item]]:
    return [(i, it) for i, it in enumerate(plan.items) if not it.paused]


def simulate(plans: list[Plan], factors=None) -> np.ndarray:
    """Last working day of each item, by plan, item and replay. NaN where it is not finished in the time looked at."""
    replays = REPLAYS if factors is None else len(factors(0, 0))
    wide, people = max(len(p.items) for p in plans), max(len(p.people) for p in plans)
    deep, days = max(len(i.steps) for p in plans for i in p.items) + 1, max(horizon(p) for p in plans)
    shape = (len(plans), wide, deep)
    idle = people  # a person who is never free; finished and missing items wait for them
    owner = np.full(shape, idle, dtype=np.int64)
    work = np.zeros((*shape, replays))
    place = np.full((len(plans), wide), -1)
    steps = np.zeros((len(plans), wide), dtype=np.int64)
    pace = np.zeros((days, len(plans), people + 1))
    for b, plan in enumerate(plans):
        number = {p.name: n for n, p in enumerate(plan.people)}
        for n, p in enumerate(plan.people):
            pace[p.away:, b, n] = p.pace
        pools = {}
        for k, (i, item) in enumerate(work_order(plan)):
            place[b, k] = i
            left = [(s, step) for s, step in enumerate(item.steps) if step.days > 0]
            steps[b, k] = len(left)
            for n, (s, step) in enumerate(left):
                owner[b, k, n] = number[step.owner]
                if factors is None:
                    if (step.kind, item.ai) not in pools:
                        pools[step.kind, item.ai] = overruns(plan, step.kind, item.ai)
                    pool = pools[step.kind, item.ai]
                    work[b, k, n] = step.days * pool[(luck(item.name, step.kind) * len(pool)).astype(int)]
                else:
                    work[b, k, n] = step.days * factors(i, s)
    rows = np.arange(len(plans))[:, None]
    cols = np.arange(replays)[None, :]
    cur = np.zeros((wide, len(plans), replays), dtype=np.int64)
    left = np.stack([work[:, k, 0] for k in range(wide)])
    who = np.stack([np.repeat(owner[:, k, :1], replays, axis=1) for k in range(wide)])
    end = np.full((wide, len(plans), replays), np.nan)
    end[steps.T == 0] = 0
    busy = np.zeros((len(plans), replays, people + 1), dtype=bool)
    used = [k for k in range(wide) if (place[:, k] >= 0).any()]
    for day in range(days):
        busy[:] = False
        busy[:, :, idle] = True
        for k in used:
            free = ~busy[rows, cols, who[k]]
            speed = pace[day][rows, who[k]] * free
            busy[rows, cols, who[k]] |= speed > 0
            left[k] -= speed
            b, r = np.nonzero((left[k] <= 1e-9) & (speed > 0))
            if len(b):
                cur[k, b, r] += 1
                c = cur[k, b, r]
                who[k, b, r] = owner[b, k, c]
                left[k, b, r] = work[b, k, c, r]
                last = c == steps[b, k]
                end[k, b[last], r[last]] = day + 1
    out = np.full((len(plans), wide, replays), np.nan)
    for b, _ in enumerate(plans):
        for k in range(wide):
            if place[b, k] >= 0:
                out[b, place[b, k]] = end[k, b]
    return out


def chance_table(plans: list[Plan]) -> np.ndarray:
    """By plan and item: share of replays done by its own freeze, and by the last freeze of the quarter."""
    ends = simulate(plans)
    out = np.zeros((*ends.shape[:2], 2))
    for b, plan in enumerate(plans):
        for i, item in enumerate(plan.items):
            out[b, i] = np.mean(ends[b, i] <= plan.freezes[item.release - 1] * 5), np.mean(ends[b, i] <= plan.freezes[1] * 5)
    return out


def chances(plan: Plan) -> dict[str, float]:
    return {item.name: float(c[0]) for item, c in zip(plan.items, chance_table([plan])[0], strict=False)}


def typical(plan: Plan, factor=None) -> dict:
    """One run at the median pace of finished work, with who worked when and who waited for whom."""
    def planned(i, s):
        item = plan.items[i]
        f = factor(i, s) if factor else float(np.median(overruns(plan, item.steps[s].kind, item.ai)))
        return item.steps[s].days * f

    people = {p.name: p for p in plan.people}
    todo = {i: [[s, planned(i, s)] for s, step in enumerate(item.steps) if step.days > 0] for i, item in work_order(plan)}
    bars: dict[int, list] = {i: [] for i in range(len(plan.items))}
    ends = {i: 0 for i, steps in todo.items() if not steps}
    waits: dict[tuple, int] = {}
    for day in range(1, horizon(plan) + 1):
        taken = set()
        for i, steps in todo.items():
            if not steps:
                continue
            step = plan.items[i].steps[steps[0][0]]
            person = people[step.owner]
            works = step.owner not in taken and day > person.away and person.pace > 0
            bar = bars[i][-1] if bars[i] else None
            if bar and bar["step"] == step.kind and bar["works"] == works and bar["to"] == day - 1:
                bar["to"] = day
            else:
                bars[i].append({"step": step.kind, "person": step.owner, "craft": person.craft, "works": works,
                                "from": day, "to": day})
            if not works:
                waits[i, step.owner] = waits.get((i, step.owner), 0) + 1
                continue
            taken.add(step.owner)
            steps[0][1] -= person.pace
            if steps[0][1] <= 1e-9:
                steps.pop(0)
                if not steps:
                    ends[i] = day
    return {"items": [{"name": it.name, "end": ends.get(i), "bars": bars[i]} for i, it in enumerate(plan.items)],
            "waits": [{"item": plan.items[i].name, "person": who, "days": d} for (i, who), d in waits.items()],
            "days": horizon(plan)}


def ai_state(plan: Plan, item: Item) -> str:
    """"yes": finished work has measured what AI does to every step left here. "few": not yet. "none": nothing to write."""
    left = [s.kind for s in item.steps if s.days > 0]
    if all(is_check(k) for k in left):
        return "none"
    return "yes" if all(len(measured(plan, k, ai)) >= ENOUGH for k in left for ai in (True, False)) else "few"
