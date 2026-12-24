"""Everything the screens ask for, built on the rules. Holds no visitor state, only answers."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import threading
from collections import OrderedDict
from dataclasses import asdict, replace
from importlib.resources import files

from .model import Assumptions, Routine, Scenario, Store, clock, slot
from .rules import (
    DAY_NAMES,
    HOLD,
    NORMAL,
    Bad,
    Evaluation,
    Option,
    Setup,
    advise,
    build_day,
    cover,
    day_kinds,
    evaluate,
    problems,
    roster,
    step_minutes,
    step_window,
    survives,
)
from .solver import SLOTS, Result, solve

ROLES = {0: "associate", 1: "trained", 2: "lead"}
KEEP = 400
QUEUE = 24


class Busy(RuntimeError):
    pass


class Unknown(ValueError):
    pass


def key_of(store: Store, routine: Routine, a: Assumptions) -> str:
    text = "\n".join(x.model_dump_json() for x in (store, routine, a))
    return hashlib.sha256(text.encode()).hexdigest()


def pack(e: Evaluation) -> dict:
    data = asdict(replace(e, options=[]))
    data["options"] = [
        {k: v for k, v in o.__dict__.items() if k != "setup"}
        | {
            "store": o.setup.store.model_dump(),
            "count_share": o.setup.count_share,
            "skip_count_on": o.setup.skip_count_on,
        }
        for o in e.options
    ]
    return data


def unpack(data: dict, routine: Routine) -> Evaluation:
    options = []
    for o in data["options"]:
        rest = {k: v for k, v in o.items() if k not in ("store", "count_share", "skip_count_on")}
        setup = Setup(Store(**o["store"]), routine, o["count_share"], o["skip_count_on"])
        options.append(Option(setup=setup, **rest))
    return Evaluation(**{**data, "options": options})


class Answers:
    """Worked-out stores by their exact input. One calculation at a time: the machine is shared."""

    def __init__(self) -> None:
        self._kept: OrderedDict[str, Evaluation] = OrderedDict()
        self._lock = threading.Lock()
        self._work = threading.Lock()
        self._waiting = 0
        packed = files(__package__).joinpath("sample_answers.json")
        self._shipped = json.loads(packed.read_text(encoding="utf-8")) if packed.is_file() else {}

    def _look(self, key: str, routine: Routine) -> Evaluation | None:
        with self._lock:
            if key in self._kept:
                self._kept.move_to_end(key)
                return self._kept[key]
        if key in self._shipped:
            return self._store(key, unpack(self._shipped[key], routine))
        return None

    def _store(self, key: str, e: Evaluation) -> Evaluation:
        with self._lock:
            self._kept[key] = e
            while len(self._kept) > KEEP:
                self._kept.popitem(last=False)
        return e

    def get(self, store: Store, routine: Routine, a: Assumptions) -> Evaluation:
        key = key_of(store, routine, a)
        if found := self._look(key, routine):
            return found
        with self.working():
            return self._look(key, routine) or self._store(key, evaluate(store, routine, a))

    def working(self):
        return _Turn(self)


class _Turn:
    def __init__(self, answers: Answers):
        self.a = answers

    def __enter__(self) -> None:
        with self.a._lock:
            if self.a._waiting >= QUEUE:
                raise Busy
            self.a._waiting += 1
        self.a._work.acquire()

    def __exit__(self, *_) -> None:
        self.a._work.release()
        with self.a._lock:
            self.a._waiting -= 1


def option_view(o: Option) -> dict:
    return {k: v for k, v in o.__dict__.items() if k != "setup"}


def store_view(e: Evaluation) -> dict:
    data = asdict(replace(e, options=[]))
    return data | {"options": [option_view(o) for o in e.options]}


def find(e: Evaluation, option: str) -> Option:
    for o in e.options:
        if o.id == option:
            return o
    raise Unknown(f"this store has no option '{option}'")


def hold_reason(e: Evaluation, sc: Scenario) -> str:
    hurdle = sc.assumptions.change_hurdle
    works = [o for o in e.options if o.passes]
    pays = [o for o in works if o.value["net"] > (0 if o.id == "as_is" else hurdle)]
    if not works:
        late = "" if e.complete else " The search ran out of time, so this is not proven."
        return "No single change we tested makes the routine fit." + late
    if not pays:
        top = max(works, key=lambda o: o.value["net"])
        return (
            f"It would fit, but it does not pay: '{top.label}' brings "
            f"${top.value['net']:,.0f} a week, under the ${hurdle:,.0f} a change has to earn."
            if top.id != "as_is"
            else f"It fits, but it costs more than it brings: ${top.value['net']:,.0f} a week."
        )
    in_time = [o for o in pays if o.lead_days <= sc.live_within_days]
    if not in_time:
        o = min(pays, key=lambda o: o.lead_days)
        return (
            f"'{o.label}' would do it but takes {o.lead_days} days, "
            f"and you want it live within {sc.live_within_days}."
        )
    o = min(in_time, key=lambda o: o.extra_hours)
    return (
        f"'{o.label}' would do it for {o.extra_hours:g} paid hours a week and bring "
        f"${o.value['net']:,.0f}. The hours are not in your budget, or pay more in another store."
    )


def totals(picks: list[Option | None], evals: list[Evaluation]) -> dict:
    live = [o for o in picks if o]
    orders = sum(e.options[0].value["orders"] for e in evals)

    def shorts(after: bool) -> float:
        out = 0.0
        for o, e in zip(picks, evals, strict=True):
            v = (o or e.options[0]).value
            out += v["orders"] * v["short_after" if after and o else "short_before"]
        return round(out / orders, 2) if orders else 0.0

    return {
        "stores": len(live),
        "of": len(evals),
        "net": sum(o.value["net"] for o in live),
        "extra_hours": sum(o.extra_hours for o in live),
        "count_hours": round(sum(o.value["count_hours"] for o in live), 1),
        "short_before": shorts(False),
        "short_after": shorts(True),
        "orders": orders,
    }


def advice(sc: Scenario, answers: Answers) -> dict:
    evals = [answers.get(s, sc.routine, sc.assumptions) for s in sc.stores]
    ids = advise(evals, sc.hours_budget, sc.live_within_days, sc.assumptions.change_hurdle)
    picks = [None if i == HOLD else find(e, i) for e, i in zip(evals, ids, strict=True)]
    return {
        "picks": [
            {"store": s.name, "option": i, "reason": hold_reason(e, sc) if i == HOLD else ""}
            for s, e, i in zip(sc.stores, evals, ids, strict=True)
        ],
        "totals": totals(picks, evals),
        "as_is_ready": sum(e.status == "go" for e in evals),
    }


def lost(setup: Setup, step_id: str, kind: str, a: Assumptions) -> str:
    """What a skipped step means on the day, in units the store knows."""
    s = setup.store
    step = next(x for x in setup.routine.steps if x.id == step_id)
    weekend = kind == "weekend"
    orders = s.orders_weekend if weekend else s.orders_weekday
    sold = s.sold_weekend if weekend else s.sold_weekday
    if step.id == "count":
        points = s.drift * setup.count_share
        more = orders * points * a.shorts_per_point / 100
        return (
            f"stock records are {points:.1f} points less accurate tomorrow, "
            f"about {more:.1f} more short orders a day until the next count"
        )
    if step.driver == "orders":
        return f"{round(orders * step.share)} orders miss their carrier"
    if step.driver == "sold":
        return f"{round(sold * step.share)} units stay in the stockroom"
    if step.driver == "cartons":
        return f"{s.cartons} cartons are not worked today"
    return "not done today"


def day_plan(o: Option, kind: str, bad: Bad, a: Assumptions) -> dict:
    setup, store = o.setup, o.setup.store
    if kind not in day_kinds(store):
        raise Unknown("this store has no such day")
    people = roster(store, kind)
    if bad.kind == "call_out" and bad.person not in [p.name for p in people]:
        raise Unknown(f"nobody called {bad.person or 'that'} works on this day")
    if bad.kind == "truck_late" and kind != "truck":
        raise Unknown("no truck comes on this day")
    day = build_day(setup, kind, bad)
    r: Result = solve(day)
    names = {s.id: s for s in setup.routine.steps}
    placed = {p.id: p for p in r.placed}
    in_day = {t.id for t in day.tasks}

    rows = []
    for p in people:
        absent = bad.kind == "call_out" and p.name == bad.person
        parts: list[dict] = []
        for sid, seats in r.seats.items():
            for s in sorted(seats):
                if p.name in seats[s]:
                    if parts and parts[-1]["step"] == sid and parts[-1]["end"] == s:
                        parts[-1]["end"] = s + 1
                    else:
                        parts.append({"step": sid, "start": s, "end": s + 1})
        parts += [{"step": "break", "start": a_, "end": b_} for n, a_, b_ in r.breaks if n == p.name]
        rows.append(
            {
                "name": p.name,
                "role": ROLES[p.level],
                "start": p.start,
                "end": p.end,
                "absent": absent,
                "parts": sorted(parts, key=lambda x: x["start"]),
            }
        )

    steps = []
    late = 8 if bad.kind == "truck_late" else 0
    for t in day.tasks:
        s, at = names[t.id], placed.get(t.id)
        lo, hi = step_window(s, store, late)
        steps.append(
            {
                "id": t.id,
                "name": s.name,
                "protected": s.protected,
                "handheld": s.handheld,
                "minutes": round(step_minutes(s, store, kind, setup.count_share)),
                "window": [clock(max(0, lo)), clock(hi)],
                "start": at and at.start,
                "end": at and at.end,
                "crew": at and at.crew,
                "locked_until": [
                    names[q].name for q in dict.fromkeys([*s.after, *s.needs]) if q in placed
                ],
                "stale": [names[q].name for q in s.after if q in in_day and q not in placed],
                "lost": "" if at else lost(setup, t.id, kind, a),
            }
        )
    steps.sort(key=lambda s: (s["start"] is None, s["start"] or 0))
    dropped = [s for s in steps if s["start"] is None]
    protected_ok = not any(s["protected"] for s in dropped)
    if r.fits:
        verdict = "Every step fits."
    elif bad.kind != "none" and protected_ok and not r.missed_breaks and not r.cover_gap:
        verdict = "The protected steps hold. The rest is dropped in the order you set."
    else:
        verdict = "The day loses: " + ", ".join(problems(r, setup.routine)) + "."
    return {
        "day": DAY_NAMES[kind],
        "situation": bad.text(),
        "open": slot(store.open),
        "close": slot(store.close),
        "slots": SLOTS,
        "people": rows,
        "steps": steps,
        "cover": [cover(store).get(s, 0) for s in range(SLOTS)],
        "cover_gap": [clock(s) for s in r.cover_gap],
        "missed_breaks": r.missed_breaks,
        "handhelds": store.handhelds,
        "fits": r.fits,
        "holds": r.fits or (bad.kind != "none" and protected_ok and survives(setup, kind, bad).fits),
        "proven": r.proven,
        "verdict": verdict,
    }


class Refused(RuntimeError):
    def __init__(self, stores: list[dict]):
        super().__init__("release refused")
        self.stores = stores


def release(sc: Scenario, picks: dict[str, str], answers: Answers) -> dict:
    """The gate. It works the stores out again and trusts nothing the screen says."""
    known = {s.name for s in sc.stores}
    if stray := [n for n in picks if n not in known]:
        raise Unknown(f"there is no store called '{stray[0][:40]}'")
    chosen: list[Option | None] = []
    evals = []
    refused = []
    for s in sc.stores:
        e = answers.get(s, sc.routine, sc.assumptions)
        evals.append(e)
        id = picks.get(s.name, HOLD)
        o = None if id == HOLD else find(e, id)
        chosen.append(o)
        if o and not o.passes:
            lead = "" if o.id == "as_is" else "This change does not make the routine fit. "
            refused.append({"store": s.name, "option": o.label, "reason": lead + e.why})
        elif o and o.lead_days > sc.live_within_days:
            text = f"Ready after {o.lead_days} days, you asked for {sc.live_within_days}."
            refused.append({"store": s.name, "option": o.label, "reason": text})
    if refused:
        raise Refused(refused)
    if not any(chosen):
        raise Unknown("no store is ticked for release")
    spent = sum(o.extra_hours for o in chosen if o)
    if spent > sc.hours_budget:
        raise Refused(
            [
                {
                    "store": "All stores",
                    "option": "Paid hours",
                    "reason": f"The release needs {spent:g} extra hours a week, "
                    f"the budget is {sc.hours_budget:g}.",
                }
            ]
        )

    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        ["store", "live_from_day", "change", "day", "step", "start", "end", "crew", "who",
         "locked_until"]
    )  # fmt: skip
    cards = []
    for s, o in zip(sc.stores, chosen, strict=True):
        if not o:
            continue
        for kind in day_kinds(o.setup.store):
            with answers.working():
                plan = day_plan(o, kind, NORMAL, sc.assumptions)
            for step in plan["steps"]:
                who = [
                    p["name"]
                    for p in plan["people"]
                    if any(part["step"] == step["id"] for part in p["parts"])
                ]
                w.writerow(
                    [_cell(s.name), o.lead_days, _cell(f"{o.label}: {o.detail}"), plan["day"],
                     _cell(step["name"]), clock(step["start"]), clock(step["end"]), step["crew"],
                     ", ".join(who), _cell(", ".join(step["locked_until"]))]
                )  # fmt: skip
        cards.append(
            {
                "store": s.name,
                "change": o.label,
                "detail": o.detail,
                "live_from_day": o.lead_days,
                "days": len(day_kinds(o.setup.store)),
            }
        )
    return {
        "routine": sc.routine.name,
        "cards": cards,
        "held": [s.name for s, o in zip(sc.stores, chosen, strict=True) if not o],
        "totals": totals(chosen, evals),
        "csv": out.getvalue(),
    }


def _cell(text: str) -> str:
    """Text a visitor typed must not become a formula when the file is opened in a spreadsheet."""
    return "'" + text if text.startswith(tuple("=+-@\t\r")) else text


def write_sample_answers() -> None:
    """python -m routinefit.desk: work out the sample stores ahead of the first visitor."""
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path

    from .sample import sample

    sc = sample()
    n = len(sc.stores)
    with ProcessPoolExecutor() as pool:
        found = pool.map(evaluate, sc.stores, [sc.routine] * n, [sc.assumptions] * n)
        data = {
            key_of(s, sc.routine, sc.assumptions): pack(e)
            for s, e in zip(sc.stores, found, strict=True)
        }
    Path(__file__).with_name("sample_answers.json").write_text(
        json.dumps(data, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    write_sample_answers()
