"""Plays the plan forward day by day, many times at once.

Each working day every person takes the top item on their list that is ready. Reviews go before own work. An item is
ready when the items before it are reviewed and the handover it waits for has arrived. What was finished today can be
picked up tomorrow.
"""
from dataclasses import dataclass, field, replace
from zlib import crc32

import numpy as np

from .model import HORIZON, Item, Plan, due_index, to_index

RUNS = 800
SEED = 20270111
MIN_FINISHED = 8
MIN_HANDOVERS = 4
DEFAULT_RATIOS = (0.8, 1.0, 1.0, 1.2, 1.3, 1.5, 1.8, 2.5)
DEFAULT_LATENESS = (0, 0, 2, 5, 10)
NOT_YET = HORIZON  # a finish on this index means: not done within the days simulated
EPS = 1e-6


def ratios(plan: Plan) -> tuple[list[float], str]:
    if len(plan.history) < MIN_FINISHED:
        return list(DEFAULT_RATIOS), "default"
    return [h.actual / h.estimate for h in plan.history], "own"


def lateness(plan: Plan, team: str) -> tuple[list[int], str]:
    own = [p.days_late for p in plan.past_handovers if p.team == team]
    return (own, "own") if len(own) >= MIN_HANDOVERS else (list(DEFAULT_LATENESS), "default")


def possible_arrivals(plan: Plan, handover) -> list[int]:
    if handover.arrived:
        return [0]
    due = to_index(plan.today, handover.due)
    late = lateness(plan, handover.team)[0]
    if due >= 0:
        return [max(0, due + n) for n in late]
    still_open = [due + n for n in late if due + n > 0]
    # Later than this team has ever been: its record says nothing any more, so it counts as promised anew for tomorrow.
    return still_open or [max(1, 1 + n) for n in late]


@dataclass
class Draws:
    runs: int
    ratio: dict[str, np.ndarray]
    arrival: dict[str, np.ndarray]


def _redrawn(rng, source, shared: np.ndarray, runs: int) -> np.ndarray:
    """One value per run, taken from that run's own redraw of the history: few past cases give a wide forecast."""
    source = np.asarray(source, dtype=float)
    pick = (shared[np.arange(runs), rng.integers(0, shared.shape[1], runs)] * len(source)).astype(int)
    return source[pick]


def draw(plan: Plan, runs: int = RUNS) -> Draws:
    # Seeded by id, not by position: the same item meets the same luck in every plan that is compared.
    def rng(key):
        return np.random.default_rng([SEED, crc32(key.encode())])

    def shared(key, n):
        return rng(key).random((runs, n))

    past = ratios(plan)[0]
    redraw = shared("history", len(past))
    ratio = {i.id: _redrawn(rng("item " + i.id), past, redraw, runs) for i in plan.items}
    arrival = {}
    for h in plan.handovers:
        source = possible_arrivals(plan, h)
        drawn = _redrawn(rng("handover " + h.id), source, shared("team " + h.team, len(source)), runs)
        arrival[h.id] = drawn.astype(int)
    return Draws(runs, ratio, arrival)


def typical(plan: Plan) -> Draws:
    """One run with the middle overrun and the middle lateness, for the picture of the plan."""
    mid = float(np.median(ratios(plan)[0]))
    return Draws(1, {i.id: np.array([mid]) for i in plan.items},
                 {h.id: np.array([int(np.median(possible_arrivals(plan, h)))]) for h in plan.handovers})


def capacity(plan: Plan, person: str) -> np.ndarray:
    cap = np.ones(HORIZON)
    for s in plan.support:
        if s.person == person:
            first = to_index(plan.today, s.monday)
            cap[max(0, first):max(0, first + 5)] -= plan.support_share
    for a in plan.person(person).away:
        cap[max(0, to_index(plan.today, a.start)):max(0, due_index(plan.today, a.end) + 1)] = 0
    return cap


def pace(plan: Plan, person: str, area: str) -> float:
    return 1.0 if area in plan.person(person).knows else plan.learning_factor


@dataclass
class State:
    left: dict[tuple, np.ndarray]
    done: dict[tuple, np.ndarray]

    def copy(self):
        return State({k: v.copy() for k, v in self.left.items()}, {k: v.copy() for k, v in self.done.items()})


@dataclass
class Result:
    plan: Plan
    state: State
    log: dict[tuple, list] = field(default_factory=dict)

    def item_finish(self, item_id: str) -> np.ndarray:
        return self.state.done["review", item_id]

    def promise_finish(self, promise_id: str) -> np.ndarray:
        return np.max([self.item_finish(i.id) for i in self.plan.items if i.promise == promise_id], axis=0)


def start(plan: Plan, draws: Draws) -> State:
    left, done = {}, {}
    for i in plan.items:
        left["build", i.id] = i.days * draws.ratio[i.id] * pace(plan, i.owner, i.area)
        left["review", i.id] = np.full(draws.runs, plan.review_days * pace(plan, i.reviewer, i.area))
        done["build", i.id] = np.full(draws.runs, NOT_YET)
        done["review", i.id] = np.full(draws.runs, NOT_YET)
    return State(left, done)


def carry_over(old: Plan, new: Plan, draws: Draws, state: State) -> State:
    """The state of the old plan as the new plan sees it: work that is done stays done."""
    state = state.copy()
    for after in new.items:
        before: Item = old.item(after.id)
        was, now = pace(old, before.owner, before.area), pace(new, after.owner, after.area)
        luck = draws.ratio[after.id]
        spent = before.days * luck - state.left["build", after.id] / was
        state.left["build", after.id] = np.maximum(0, after.days * luck - spent) * now
        was, now = pace(old, before.reviewer, before.area), pace(new, after.reviewer, after.area)
        state.left["review", after.id] = state.left["review", after.id] / was * now
    return state


def simulate(plan: Plan, draws: Draws, *, state: State | None = None, first: int = 0, stop: int = HORIZON,
             keep_log: bool = False) -> Result:
    state = state.copy() if state else start(plan, draws)
    left, done = state.left, state.done
    caps = {p.name: capacity(plan, p.name) for p in plan.people}
    tasks = [(("review", i.id), i.reviewer, [("build", i.id)], None) for i in plan.items]
    tasks += [(("build", i.id), i.owner, [("review", a) for a in i.after], i.handover) for i in plan.items]
    log: dict[tuple, list] = {}
    still = {key: open_runs if (open_runs := done[key] == NOT_YET).any() else None for key, *_ in tasks}
    opens: dict[tuple, np.ndarray] = {}  # first day on which a task can be worked on, once that is settled in every run
    for day in range(first, stop):
        tasks = [t for t in tasks if still[t[0]] is not None]
        if not tasks:
            break
        free = {name: np.full(draws.runs, caps[name][day]) for name in caps if caps[name][day] > 0}
        for key, person, before, handover in tasks:
            if person not in free:
                continue
            if key in opens:
                ready = still[key] & (opens[key] <= day)
            else:
                start_day = draws.arrival[handover] if handover else np.zeros(draws.runs, dtype=int)
                for other in before:
                    start_day = np.maximum(start_day, done[other] + 1)
                if (start_day <= NOT_YET).all():
                    opens[key] = start_day
                ready = still[key] & (start_day <= day)
            if not ready.any():
                continue
            used = np.minimum(free[person], left[key]) * ready
            free[person] = free[person] - used
            left[key] = left[key] - used
            ended = ready & (left[key] <= EPS)
            if ended.any():
                done[key] = np.where(ended, day, done[key])
                open_runs = still[key] & ~ended
                still[key] = open_runs if open_runs.any() else None
            if keep_log and used[0] > EPS:
                log.setdefault(key, []).append((day, float(used[0])))
    return Result(plan, state, log)


def chance(plan: Plan, result: Result, promise_id: str) -> float:
    due = due_index(plan.today, plan.promise(promise_id).due)
    return float((result.promise_finish(promise_id) <= due).mean() * 100)


def chances(plan: Plan, result: Result) -> dict[str, float]:
    return {p.id: chance(plan, result, p.id) for p in plan.promises}


def safe_day(finish: np.ndarray, hold_at: int) -> int:
    """The first day by which at least hold_at percent of the runs are finished."""
    ordered = np.sort(finish)
    return int(ordered[int(np.ceil(len(ordered) * hold_at / 100)) - 1])


def with_luck(draws: Draws, *, ratio=None, arrival=None) -> Draws:
    return replace(draws, ratio={**draws.ratio, **(ratio or {})}, arrival={**draws.arrival, **(arrival or {})})
