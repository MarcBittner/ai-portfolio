"""From a store and a routine to a release decision.

A store may run the routine when every step fits on every kind of day, and the protected steps
still fit when any one person is missing or the truck is two hours late. On a call-out a trained
person may stand in for the lead, and the selling floor may run one person short, never empty.
"""

from __future__ import annotations

import math
import time
from collections.abc import Iterator
from dataclasses import dataclass, field, replace

from .model import (
    LEVELS,
    MAX_SHIFTS,
    Assumptions,
    Edge,
    Routine,
    Step,
    Store,
    clock,
    format_roster,
    parse_roster,
    slot,
)
from .solver import (
    SLOTS,
    STOP_AT,
    TRAINED,
    Day,
    Person,
    Result,
    Task,
    fits,
    out_of_time,
    solve,
)

TRUCK, PLAIN, WEEKEND = "truck", "plain", "weekend"
DAY_NAMES = {TRUCK: "Truck day", PLAIN: "Weekday, no truck", WEEKEND: "Weekend day"}
LATE = 8
PROTECTED_WEIGHT = 200


@dataclass(frozen=True)
class Bad:
    kind: str = "none"  # none, call_out, truck_late
    person: str = ""

    def text(self) -> str:
        if self.kind == "call_out":
            return f"{self.person} calls out"
        return "the truck is two hours late" if self.kind == "truck_late" else "a normal day"


NORMAL = Bad()


@dataclass(frozen=True)
class Setup:
    """A store with one change applied, and how often it then counts how much of the floor."""

    store: Store
    routine: Routine
    count_share: float = 1.0
    skip_count_on: str = ""


def day_kinds(store: Store) -> dict[str, int]:
    """Kinds of day in a week, with how many there are of each."""
    kinds = {TRUCK: store.truck_days, PLAIN: 5 - store.truck_days, WEEKEND: 2}
    return {k: n for k, n in kinds.items() if n}


def roster(store: Store, kind: str) -> list[Person]:
    return parse_roster(store.roster_weekend if kind == WEEKEND else store.roster_weekday)


def step_minutes(step: Step, store: Store, kind: str, count_share: float = 1.0) -> float:
    weekend = kind == WEEKEND
    units = {
        "fixed": 0,
        "floor_units": store.floor_units,
        "cartons": store.cartons if kind == TRUCK else 0,
        "orders": store.orders_weekend if weekend else store.orders_weekday,
        "sold": store.sold_weekend if weekend else store.sold_weekday,
    }[step.driver]
    minutes = step.fixed_minutes + step.minutes_per_unit * step.share * units
    if step.carries:
        minutes *= 1 + store.stockroom_extra_pct / 100
    return minutes * (count_share if step.id == "count" else 1)


def step_window(step: Step, store: Store, late: int = 0) -> tuple[int, int]:
    at = {
        "open": slot(store.open),
        "close": slot(store.close),
        "truck": slot(store.truck_time) + late,
        "carrier_am": slot(store.carrier_am),
        "carrier_pm": slot(store.carrier_pm),
    }

    def when(e: Edge) -> int:
        return at[e.anchor] + e.minutes // 15

    lo = max(when(step.start_from), slot(store.earliest_start))
    return lo, max(0, min(when(step.finish_by), SLOTS))


def cover(store: Store) -> dict[int, int]:
    busy = range(slot(store.busy_from), slot(store.busy_to))
    return {
        s: max(store.floor_quiet, store.floor_busy) if s in busy else store.floor_quiet
        for s in range(slot(store.open), slot(store.close))
    }


def build_day(setup: Setup, kind: str, bad: Bad = NORMAL, protected_only: bool = False) -> Day:
    store = setup.store
    people = roster(store, kind)
    need = cover(store)
    if bad.kind == "call_out":
        people = [p for p in people if p.name != bad.person]
        need = {s: max(min(n, 1), n - 1) for s, n in need.items()}
    late = LATE if bad.kind == "truck_late" else 0
    tasks = []
    for step in setup.routine.steps:
        if step.days == "truck" and kind != TRUCK:
            continue
        if step.id == "count" and setup.skip_count_on == kind:
            continue
        if protected_only and not step.protected:
            continue
        minutes = step_minutes(step, store, kind, setup.count_share)
        if minutes <= 0:
            continue
        lo, hi = step_window(step, store, late)
        level = LEVELS[step.who]
        if bad.kind == "call_out":
            level = min(level, TRAINED)
        tasks.append(
            Task(
                id=step.id,
                work=math.ceil(round(minutes / 15, 6)),
                lo=lo,
                hi=hi,
                level=level,
                handheld=step.handheld,
                crew_min=step.crew_min,
                crew_max=step.crew_max,
                weight=PROTECTED_WEIGHT if step.protected else step.keep,
                after=step.after,
                needs=step.needs,
            )
        )
    return Day(people, tasks, store.handhelds, need)


def bad_days(store: Store, kind: str) -> list[Bad]:
    """Every different call-out, and the late truck."""
    seen, out = set(), []
    for p in roster(store, kind):
        if (p.level, p.start, p.end) not in seen:
            seen.add((p.level, p.start, p.end))
            out.append(Bad("call_out", p.name))
    if kind == TRUCK:
        out.append(Bad("truck_late"))
    return out


def survives(setup: Setup, kind: str, bad: Bad) -> Result:
    return solve(build_day(setup, kind, bad, protected_only=True), names=False)


def passes(setup: Setup, kinds: list[str]) -> bool:
    """The release gate, stopping at the first failure."""
    return all(fits(build_day(setup, k)) for k in kinds) and all(
        fits(build_day(setup, k, b, protected_only=True))
        for k in kinds
        for b in bad_days(setup.store, k)
    )


def problems(r: Result, routine: Routine) -> list[str]:
    names = {s.id: s.name for s in routine.steps}
    out = [names[i] for i in r.dropped]
    if r.missed_breaks:
        out.append("Breaks for " + ", ".join(r.missed_breaks))
    if r.cover_gap:
        out.append(f"Selling floor below its minimum from {clock(r.cover_gap[0])}")
    if not r.proven:
        out.append("No proof within the time limit")
    return out


LIMITS = {
    "handhelds": "handhelds",
    "trained": "people trained on the handheld",
    "people": "people",
    "order": "the order of the steps",
}


def _relax(day: Day, limit: str) -> Day:
    if limit == "handhelds":
        return replace(day, handhelds=day.handhelds + 4)
    if limit == "trained":
        return replace(day, people=[replace(p, level=max(p.level, TRAINED)) for p in day.people])
    if limit == "people":
        extra = [Person(f"Extra {i}", 0, 0, SLOTS) for i in range(2)]
        return replace(day, people=[*day.people, *extra], breaks=day.breaks)
    return replace(day, tasks=[replace(t, after=[]) for t in day.tasks])


def limits_of(day: Day) -> dict[str, bool]:
    """Which single limit, lifted alone, would make this day fit."""
    return {k: fits(_relax(day, k)) for k in LIMITS}


def why(limits: dict[str, bool]) -> str:
    yes = [LIMITS[k] for k, v in limits.items() if v]
    if not yes:
        return "No single limit explains it: people, training, handhelds and order all bind together."
    text = "Short of " + " or ".join(yes) + "."
    if limits.get("order") and len(yes) == 1:
        text = "The order of the steps is the limit: done in any order they would fit."
    elif limits.get("order"):
        rest = [LIMITS[k] for k, v in limits.items() if v and k != "order"]
        text = f"Short of {' or '.join(rest)}, because the steps have to wait for each other."
    if not limits["people"]:
        text += " Two more untrained people all day would not fix it."
    return text


@dataclass
class Option:
    id: str
    label: str
    detail: str
    passes: bool
    setup: Setup
    lead_days: int = 0
    extra_hours: float = 0
    cost: float = 0
    value: dict = field(default_factory=dict)


def count_days(setup: Setup) -> int:
    kinds = day_kinds(setup.store)
    return 7 - (kinds.get(setup.skip_count_on, 0) if setup.skip_count_on else 0)


def weekly_value(setup: Setup, a: Assumptions, extra_hours: float, cost: float) -> dict:
    """What one week is worth against the current routine, which counts once a week."""
    s = setup.store
    step = next(x for x in setup.routine.steps if x.id == "count")
    kinds = day_kinds(s)
    counts = count_days(setup)

    def accuracy(counts_per_week: float) -> float:
        # Between counts the error grows a little every day; this is the average over the gap.
        days_old = (7 / counts_per_week - 1) / 2 if counts_per_week else 7
        return max(0.0, a.accuracy_after_count - s.drift * days_old)

    def short_rate(acc: float) -> float:
        return min(1.0, (100 - acc) * a.shorts_per_point / 100)

    before, after = accuracy(1), accuracy(counts * setup.count_share)
    orders = 5 * s.orders_weekday + 2 * s.orders_weekend
    sold = 5 * s.sold_weekday + 2 * s.sold_weekend
    hours = sum(
        n * step_minutes(step, s, k, setup.count_share) / 60
        for k, n in kinds.items()
        if k != setup.skip_count_on
    )
    hours_before = step_minutes(step, s, WEEKEND) / 60
    shorts_saved = orders * (short_rate(before) - short_rate(after))
    sales = sold * (after - before) / 100 * a.lost_sale_share * a.margin_per_unit
    count_labour = (hours - hours_before) * s.wage
    extra_labour = extra_hours * s.wage
    return {
        "accuracy_before": round(before, 2),
        "accuracy_after": round(after, 2),
        "short_before": round(100 * short_rate(before), 2),
        "short_after": round(100 * short_rate(after), 2),
        "orders": orders,
        "shorts_saved": round(shorts_saved, 1),
        "gain_shorts": round(shorts_saved * a.cost_per_short),
        "gain_sales": round(sales),
        "count_hours": round(hours - hours_before, 1),
        "count_labour": round(count_labour),
        "extra_labour": round(extra_labour),
        "other_cost": round(cost),
        "net": round(shorts_saved * a.cost_per_short + sales - count_labour - extra_labour - cost),
    }


def _with_roster(store: Store, kind: str, people: list[Person]) -> Store:
    name = "roster_weekend" if kind == WEEKEND else "roster_weekday"
    return store.model_copy(update={name: format_roster(people)})


def _groups(setup: Setup) -> Iterator[tuple[str, list[str]]]:
    """Kinds of day that share a roster."""
    kinds = list(day_kinds(setup.store))
    yield "weekday", [k for k in kinds if k != WEEKEND]
    yield "weekend", [WEEKEND]


def _change_rosters(setup: Setup, failing: set[str], variants) -> tuple[Setup, list[str]] | None:
    """Fix each failing roster on its own; None when one of them cannot be fixed this way."""
    notes = []
    for label, kinds in _groups(setup):
        if not failing & set(kinds):
            continue
        for people, note in variants(setup.store, kinds[0]):
            trial = replace(setup, store=_with_roster(setup.store, kinds[0], people))
            if passes(trial, kinds):
                setup = trial
                notes.append(f"{label}: {note}")
                break
        else:
            return None
    return setup, notes


def _moves(store: Store, kind: str):
    people = roster(store, kind)
    first = slot(store.earliest_start)
    for delta in (-2, 2, -4, 4, -6, 6, -8, 8):
        seen = set()
        for i, p in enumerate(people):
            key = (p.level, p.start, p.end)
            if key in seen or p.start + delta < first or p.end + delta > SLOTS:
                continue
            seen.add(key)
            moved = replace(p, start=p.start + delta, end=p.end + delta)
            yield (
                [*people[:i], moved, *people[i + 1 :]],
                (
                    f"{p.name} {clock(p.start)}-{clock(p.end)} becomes "
                    f"{clock(moved.start)}-{clock(moved.end)}"
                ),
            )


def _extra(store: Store, kind: str):
    people = roster(store, kind)
    opens, first = slot(store.open), slot(store.earliest_start)
    if len(people) >= MAX_SHIFTS:
        return
    last = min(slot(store.close) + 4, SLOTS) - 16
    for at in dict.fromkeys([opens - 12, opens - 8, opens - 4, opens, opens + 12, last]):
        start = max(first, at)
        end = min(start + 16, SLOTS)
        yield [*people, Person("x", TRAINED, start, end)], f"trained {clock(start)}-{clock(end)}"


def options(store: Store, routine: Routine, a: Assumptions, failing: set[str]) -> list[Option]:
    base = Setup(store, routine)
    kinds = list(day_kinds(store))
    out: list[Option] = []

    def offer(id, label, detail, setup, ok=None, **kw) -> None:
        o = Option(id, label, detail, passes(setup, kinds) if ok is None else ok, setup, **kw)
        o.value = weekly_value(setup, a, o.extra_hours, o.cost)
        out.append(o)

    offer("as_is", "Release as it is", "No change to the store", base, ok=not failing)
    if failing:
        moved = _change_rosters(base, failing, _moves)
        offer(
            "move_shift",
            "Move one shift",
            "; ".join(moved[1]) if moved else "Tried every shift up to two hours either way",
            moved[0] if moved else base,
            ok=bool(moved),
            lead_days=store.shift_notice_days,
        )
        added = _change_rosters(base, failing, _extra)
        days = sum(
            n for k, n in day_kinds(store).items()
            if any(k in g and failing & set(g) for _, g in _groups(base))
        )  # fmt: skip
        offer(
            "add_shift",
            "Add a 4 hour shift",
            "; ".join(added[1]) if added else "Tried a trained person from three hours before opening to an hour after closing",
            added[0] if added else base,
            ok=bool(added),
            lead_days=store.shift_notice_days,
            extra_hours=4 * days,
        )
        offer(
            "handheld",
            "Buy one more handheld",
            f"{store.handhelds} becomes {store.handhelds + 1}",
            replace(base, store=store.model_copy(update={"handhelds": store.handhelds + 1})),
            lead_days=a.handheld_days,
            cost=a.handheld_week,
        )
        trained = store
        for kind in {WEEKEND, kinds[0]}:
            people = roster(store, kind)
            # The earliest untrained starter is the one who is there while the count runs.
            pick = min((p for p in people if p.level == 0), key=lambda p: p.start, default=None)
            if pick:
                up = [replace(p, level=TRAINED) if p is pick else p for p in people]
                trained = _with_roster(trained, kind, up)
        offer(
            "train",
            "Train one more person",
            "The associate who starts first learns the handheld",
            replace(base, store=trained),
            lead_days=a.training_days,
            cost=a.training_week,
        )
        if store.truck_days:
            best = None
            for delta in (-8, -4, 4, 8):
                at = slot(store.truck_time) + delta
                if not slot(store.earliest_start) <= at < slot(store.close):
                    continue
                trial = replace(base, store=store.model_copy(update={"truck_time": clock(at)}))
                if passes(trial, kinds):
                    best = trial
                    break
            offer(
                "truck",
                "Book another truck slot",
                f"{store.truck_time} becomes {best.store.truck_time}"
                if best
                else "Tried one and two hours either way",
                best or base,
                ok=best is not None,
                lead_days=a.truck_slot_days,
                cost=a.truck_slot_each * store.truck_days,
            )
    offer(
        "half_floor",
        "Count half the floor each day",
        "Every rail is counted every second day",
        replace(base, count_share=0.5),
    )
    if store.truck_days:
        offer(
            "skip_truck",
            "No count on truck days",
            f"{7 - store.truck_days} counts a week instead of 7",
            replace(base, skip_count_on=TRUCK),
        )
    return out


@dataclass
class Evaluation:
    status: str  # go, fragile, no
    days: list[dict]
    bad: list[dict]
    why: str
    limits: dict[str, bool]
    options: list[Option]
    today: list[str]
    complete: bool = True  # False when the search for fixes ran out of time


def today_breaks(store: Store, routine: Routine) -> list[str]:
    """What the store misses already now, on days without the count: not the new routine's fault."""
    steps = [
        s.model_copy(update={"after": [a for a in s.after if a != "count"],
                             "needs": [a for a in s.needs if a != "count"]})
        for s in routine.steps
        if s.id != "count"
    ]  # fmt: skip
    if not steps:
        return []
    old = Setup(store, routine.model_copy(update={"steps": steps}))
    found: list[str] = []
    for kind in day_kinds(store):
        r = solve(build_day(old, kind), names=False)
        if not r.fits:
            found += [f"{p} ({DAY_NAMES[kind].lower()})" for p in problems(r, routine)]
        for b in bad_days(store, kind):
            r = survives(old, kind, b)
            if not r.fits:
                found += [f"{p} (when {b.text()})" for p in problems(r, routine)]
    return list(dict.fromkeys(found))


def evaluate(
    store: Store, routine: Routine, a: Assumptions, seconds: float = 45
) -> Evaluation:
    token = STOP_AT.set(time.monotonic() + seconds)
    try:
        result = _evaluate(store, routine, a)
        result.complete = not out_of_time()
        return result
    finally:
        STOP_AT.reset(token)


def _evaluate(store: Store, routine: Routine, a: Assumptions) -> Evaluation:
    base = Setup(store, routine)
    days, bad, failing = [], [], set()
    limits: dict[str, bool] = {}
    for kind, n in day_kinds(store).items():
        day = build_day(base, kind)
        r = solve(day, names=False)
        days.append(
            {"kind": kind, "name": DAY_NAMES[kind], "per_week": n, "fits": r.fits,
             "breaks_at": problems(r, routine)}
        )  # fmt: skip
        if not r.fits:
            failing.add(kind)
            limits = limits or limits_of(day)
    normal_ok = not failing
    for kind in day_kinds(store):
        for b in bad_days(store, kind):
            r = survives(base, kind, b)
            if not r.fits:
                failing.add(kind)
                bad.append(
                    {"kind": kind, "name": DAY_NAMES[kind], "bad": b.kind, "person": b.person,
                     "text": b.text(), "breaks_at": problems(r, routine)}
                )  # fmt: skip
    if not normal_ok:
        status, reason = "no", why(limits)
    elif bad:
        status = "fragile"
        reason = (
            f"Fits on a normal day, but when {bad[0]['text']} "
            f"({bad[0]['name'].lower()}) it loses: {', '.join(bad[0]['breaks_at'])}."
        )
    else:
        status, reason = "go", "Every step fits, also with one person missing or a late truck."
    return Evaluation(
        status, days, bad, reason, limits,
        options(store, routine, a, failing), today_breaks(store, routine),
    )  # fmt: skip


HOLD = "hold"


def usable(o: Option, live_within_days: int) -> bool:
    return o.passes and o.lead_days <= live_within_days


def advise(
    evals: list[Evaluation], hours_budget: float, live_within_days: int, change_hurdle: float = 0
) -> list[str]:
    """The best option per store: most money a week in total, within the paid hours to spare.

    Exact: the best total is kept for every number of hours spent so far. Holding a store costs
    and earns nothing, so a store whose best fix loses money is held. A change to a store has to
    clear a small hurdle, so nobody is asked to change a rhythm for a few dollars.
    """
    best: dict[float, tuple[float, list[str]]] = {0: (0, [])}
    for e in evals:
        choices = [(HOLD, 0.0, 0.0)] + [
            (o.id, o.extra_hours, score)
            for o in e.options
            if usable(o, live_within_days)
            and (score := o.value["net"] - (0 if o.id == "as_is" else change_hurdle)) > 0
        ]
        step: dict[float, tuple[float, list[str]]] = {}
        for spent, (net, picks) in best.items():
            for id, hours, gain in choices:
                h = spent + hours
                if h <= hours_budget and (h not in step or net + gain > step[h][0]):
                    step[h] = (net + gain, [*picks, id])
        best = step
    return min(best.items(), key=lambda kv: (-kv[1][0], kv[0]))[1][1]
