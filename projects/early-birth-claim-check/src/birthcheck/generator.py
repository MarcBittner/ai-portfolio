"""Makes the invented plans. The true effect of the program is set here, before any check is run.

Each mother's weeks are played forward: she may sign up, talk to a care worker, and her pregnancy
may end. The program lowers the weekly chance of an early birth from the week after her first talk,
by the plan's `effect`. Joining depends only on things that are written down, so nothing hidden
separates members from others. Real programs cannot promise that.
"""

from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import pandas as pd

YEAR_FIRST = date(2026, 1, 1)
YEAR_LAST = date(2026, 12, 31)
WEEKS = 44  # weeks of pregnancy that are played forward


@dataclass(frozen=True)
class Plan:
    name: str
    births: int  # pregnancies that end in the year, about
    effect: float  # share by which the program lowers the weekly chance of an early birth
    join_early: float  # log-odds of signing up in a week, weeks 8 to 25
    join_late: float  # the same from week 26
    join_slope: float  # change per week from week 26


# The truth: A is helped, B is not, C is helped but small.
PLANS = (
    Plan("A", 9500, 0.35, -3.7, -3.9, 0.0),
    Plan("B", 6500, 0.00, -5.6, -3.4, 0.12),
    Plan("C", 900, 0.35, -3.8, -4.0, 0.0),
)
PAGE_SEED = 20261231


def nothing(plan: Plan) -> Plan:
    return replace(plan, effect=0.0)


def _days(d: date) -> int:
    return d.toordinal()


def _early_shape() -> np.ndarray:
    """Weekly chance of birth in weeks 20 to 36 for a mother with no extra risk."""
    shape = np.zeros(WEEKS)
    for w in range(20, 37):
        shape[w] = 0.0015 * np.exp(0.17 * max(0, w - 24))
    return shape


def _expit(x):
    return 1 / (1 + np.exp(-x))


def _first(hit: np.ndarray) -> np.ndarray:
    """Index of the first True in each row, or -1."""
    return np.where(hit.any(axis=1), hit.argmax(axis=1), -1)


def join_chance(plan: Plan, x: dict, bp_known: np.ndarray, diab_known: np.ndarray, er_before: np.ndarray):
    """Chance of signing up in each week, from what is known before that week."""
    week = np.arange(WEEKS)
    base = np.where(week < 26, plan.join_early, plan.join_late + plan.join_slope * (week - 26))
    logit = (
        base[None, :]
        + (0.55 * x["earlier_early"] + 0.30 * x["twins"] - 0.012 * x["distance"] - 0.025 * (x["age"] - 28))[:, None]
        + 0.40 * bp_known
        + 0.30 * diab_known
        + 0.25 * np.minimum(er_before, 3)
    )
    q = _expit(logit)
    q[:, :6] = 0
    q[:, 41:] = 0
    return q


def talk_delays(rng: np.random.Generator, n: int) -> np.ndarray:
    """Days from signing up to the first, second and third talk; a large number means never."""
    never = 10_000
    first = np.where(rng.random(n) < 0.88, 2 + rng.geometric(0.16, n), never)
    second = np.where(rng.random(n) < 0.86, first + 5 + rng.integers(0, 12, n), never)
    third = np.where(rng.random(n) < 0.86, second + 5 + rng.integers(0, 12, n), never)
    return np.minimum(np.stack([first, second, third], axis=1), never)


def _one_plan(plan: Plan, rng: np.random.Generator) -> dict:
    # Conceptions are spread over a longer stretch and then cut to births of the year, so that
    # early and late births of the year are both there in their natural share.
    span_first = _days(YEAR_FIRST) - WEEKS * 7
    span_last = _days(YEAR_LAST)
    n = int(plan.births * (span_last - span_first) / (span_last - _days(YEAR_FIRST)) * 1.03)
    start = rng.integers(span_first, span_last + 1, n)
    age = np.clip(rng.normal(28, 5.5, n).round(), 17, 45).astype(int)
    distance = np.round(rng.gamma(2.0, 7.0, n), 1)
    earlier = np.minimum(rng.poisson(0.9, n), 5)
    earlier_early = ((earlier > 0) & (rng.random(n) < 0.11)).astype(int)
    twins = (rng.random(n) < 0.025).astype(int)
    week = np.arange(WEEKS)
    has_bp = rng.random(n) < 0.11
    bp_day = np.where(has_bp, rng.integers(0, 33 * 7, n), 10_000)
    has_diab = rng.random(n) < 0.09
    diab_day = np.where(has_diab, rng.integers(12 * 7, 30 * 7, n), 10_000)
    er_day = np.where(rng.random((n, 3)) < [0.22, 0.09, 0.04], rng.integers(0, 34 * 7, (n, 3)), 10_000)

    week_start = week * 7
    bp_known = (bp_day[:, None] < week_start[None, :]).astype(float)
    diab_known = (diab_day[:, None] < week_start[None, :]).astype(float)
    er_before = (er_day[:, :, None] < week_start[None, None, :]).sum(axis=1)
    x = {"age": age, "distance": distance, "earlier_early": earlier_early, "twins": twins}

    q = join_chance(plan, x, bp_known, diab_known, er_before)
    signup_week = _first(rng.random((n, WEEKS)) < q)
    signup = np.where(signup_week >= 0, signup_week * 7 + rng.integers(0, 7, n), 10_000)
    talks = signup[:, None] + talk_delays(rng, n)
    talks = np.where(talks >= 10_000, 10_000, talks)

    risk = np.exp(
        1.0 * earlier_early
        + 1.9 * twins
        + 0.55 * has_bp
        + 0.35 * has_diab
        + 0.012 * np.abs(age - 27)
        + 0.004 * distance
    )
    hazard = _early_shape()[None, :] * risk[:, None] * np.exp(0.22 * np.minimum(er_before, 3))
    hazard = np.minimum(hazard, 0.6)
    on = week[None, :] > (talks[:, 0] // 7)[:, None]
    early_week = _first(rng.random((n, WEEKS)) < hazard * np.where(on, 1 - plan.effect, 1.0))

    loss_hazard = np.zeros(WEEKS)
    loss_hazard[6:20] = 0.0055
    loss_week = _first(rng.random((n, WEEKS)) < loss_hazard[None, :])
    term_week = rng.choice([37, 38, 39, 40, 41], n, p=[0.08, 0.17, 0.35, 0.28, 0.12])
    end_week = np.where(loss_week >= 0, loss_week, np.where(early_week >= 0, early_week, term_week))
    end_day = end_week * 7 + rng.integers(0, 7, n)

    end_date = start + end_day
    keep = (end_date >= _days(YEAR_FIRST)) & (end_date <= _days(YEAR_LAST))
    idx = np.flatnonzero(keep)
    return {
        "plan": plan,
        "start": start[idx],
        "end_day": end_day[idx],
        "end_week": end_week[idx],
        "age": age[idx],
        "distance": distance[idx],
        "earlier": earlier[idx],
        "earlier_early": earlier_early[idx],
        "twins": twins[idx],
        "bp_day": bp_day[idx],
        "diab_day": diab_day[idx],
        "er_day": er_day[idx],
        "signup": signup[idx],
        "talks": talks[idx],
        "risk": risk[idx],
    }


def _date(ordinals) -> np.ndarray:
    return (np.asarray(ordinals, dtype="int64") - date(1970, 1, 1).toordinal()).astype("datetime64[D]")


def _costs(w: dict, rng: np.random.Generator) -> np.ndarray:
    """Mother's delivery and newborn's stay in dollars. A few very early births cost very much."""
    n = len(w["end_week"])
    mother = rng.lognormal(np.log(9000), 0.25, n)
    week = w["end_week"]
    middle = np.select([week < 28, week < 32, week < 34, week < 37], [210_000, 95_000, 42_000, 11_000], 2_600)
    spread = np.where(week < 37, 0.75, 0.35)
    baby = rng.lognormal(np.log(middle), spread) * (1 + w["twins"])
    return np.round(np.where(week < 20, rng.lognormal(np.log(2200), 0.3, n), mother + baby), 2)


def make(plans=PLANS, seed: int = PAGE_SEED, traps: bool = True) -> tuple[dict, dict]:
    """The raw tables a plan and the program would hand over, and the hidden truth per plan."""
    rows = {k: [] for k in ("coverage", "dating", "endings", "claims", "mothers", "history", "signups", "talks")}
    truth = {}
    for number, plan in enumerate(plans):
        rng = np.random.default_rng([seed, number])
        w = _one_plan(plan, rng)
        n = len(w["start"])
        truth[plan.name] = w
        person = np.array([f"{plan.name}{number}-{i:06d}" for i in range(n)], dtype=object)
        w["person"] = person
        start, end = w["start"], w["start"] + w["end_day"]
        cover_from = start - rng.integers(30, 600, n)
        cover_to = np.full(n, _days(date(2027, 12, 31)))
        if traps:
            left = np.flatnonzero((rng.random(n) < 0.025) & (w["end_day"] > 150))
            cover_to[left] = start[left] + rng.integers(100, w["end_day"][left])

        def add(table, **cols):
            rows[table].append(pd.DataFrame({"plan": plan.name, **cols}))

        add("coverage", person_id=person, start_date=_date(cover_from), end_date=_date(cover_to))
        add("mothers", person_id=person, birth_date=_date(start - (w["age"] * 365.25 + 100).astype(int)),
            distance_km=w["distance"])
        # First dating by the last period; some are corrected by an ultrasound later.
        corrected = (rng.random(n) < 0.18) & (w["end_day"] > 90) if traps else np.zeros(n, bool)
        wrong_by = np.where(corrected, rng.choice([-1, 1], n) * rng.integers(8, 22, n), 0)
        add("dating", person_id=person, recorded_on=_date(start + 45), start_date=_date(start + wrong_by),
            method="last period")
        c = np.flatnonzero(corrected)
        add("dating", person_id=person[c], recorded_on=_date(start[c] + 80), start_date=_date(start[c]),
            method="ultrasound")

        seen = end <= cover_to  # the plan gets no record of an ending after she has left
        e = np.flatnonzero(seen)
        add("endings", person_id=person[e], end_date=_date(end[e]))
        cost = _costs(w, rng)
        # Two bill lines for a birth: the mother's delivery and, a few days on, the newborn's stay.
        born = w["end_week"][e] >= 20
        mother = np.round(np.where(born, np.minimum(cost[e], rng.lognormal(np.log(9000), 0.25, len(e))), cost[e]), 2)
        add("claims", person_id=person[e], service_date=_date(end[e]), amount=mother)
        b = np.flatnonzero(born)
        add("claims", person_id=person[e][b], service_date=_date(end[e][b] + rng.integers(0, 4, len(b))),
            amount=np.round(cost[e][b] - mother[b], 2))

        history_day, history_who, history_kind = [], [], []

        def event(mask, day, kind):
            i = np.flatnonzero(mask)
            history_who.extend(person[i])
            history_day.extend(day[i])
            history_kind.extend([kind] * len(i))

        for k in range(1, 6):
            event(w["earlier"] >= k, start - 500 * k, "earlier birth")
        event(w["earlier_early"] == 1, start - 500, "earlier early birth")
        event(w["twins"] == 1, start + 40, "twins")
        event(w["bp_day"] < w["end_day"], start + w["bp_day"], "high blood pressure")
        event(w["diab_day"] < w["end_day"], start + w["diab_day"], "diabetes")
        for k in range(3):
            event(w["er_day"][:, k] < w["end_day"], start + w["er_day"][:, k], "emergency visit")
        add("history", person_id=np.array(history_who, dtype=object), event_date=_date(history_day),
            kind=np.array(history_kind, dtype=object))

        joined = np.flatnonzero((w["signup"] < w["end_day"]) & (start + w["signup"] <= cover_to))
        add("signups", person_id=person[joined], signup_date=_date(start[joined] + w["signup"][joined]))
        for k in range(3):
            t = np.flatnonzero((w["talks"][:, k] <= w["end_day"]) & (start + w["talks"][:, k] <= cover_to))
            held = start[t] + w["talks"][t, k]
            late = np.where((rng.random(len(t)) < 0.12) & traps, rng.integers(2, 20, len(t)), 0)
            add("talks", person_id=person[t], talk_date=_date(held), entered_date=_date(held + late))

        if traps:
            _second_pregnancies(w, rng, add, n)
            _plan_changes(plans, number, w, rng, add, n)

    raw = {name: pd.concat(parts, ignore_index=True) for name, parts in rows.items()}
    return raw, truth


def _second_pregnancies(w: dict, rng, add, n: int) -> None:
    """Some mothers lost an earlier pregnancy in the same year."""
    start = w["start"]
    room = np.flatnonzero(start >= _days(date(2026, 4, 1)))
    i = rng.choice(room, size=max(1, n // 250), replace=False)
    first_start = start[i] - 140
    lost = first_start + rng.integers(50, 100, len(i))
    keep = lost >= _days(YEAR_FIRST)
    i, first_start, lost = i[keep], first_start[keep], lost[keep]
    person = w["person"][i]
    add("dating", person_id=person, recorded_on=_date(first_start + 45), start_date=_date(first_start),
        method="last period")
    add("endings", person_id=person, end_date=_date(lost))
    add("claims", person_id=person, service_date=_date(lost),
        amount=np.round(rng.lognormal(np.log(2200), 0.3, len(i)), 2))


def _plan_changes(plans, number: int, w: dict, rng, add, n: int) -> None:
    """Some mothers were in another plan for the first weeks: that plan never sees the birth."""
    other = plans[(number + 1) % len(plans)].name
    if other == plans[number].name:
        return
    i = rng.choice(np.flatnonzero(w["end_day"] > 150), size=max(1, n // 120), replace=False)
    start, person = w["start"][i], w["person"][i]
    moved = start + rng.integers(70, 120, len(i))
    add("coverage", plan=other, person_id=person, start_date=_date(start - 200), end_date=_date(moved - 1))
    add("mothers", plan=other, person_id=person,
        birth_date=_date(start - (w["age"][i] * 365.25 + 100).astype(int)), distance_km=w["distance"][i])
    add("dating", plan=other, person_id=person, recorded_on=_date(start + 45), start_date=_date(start),
        method="last period")
