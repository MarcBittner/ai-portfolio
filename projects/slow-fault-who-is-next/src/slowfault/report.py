"""Turns a run into the words and figures on the page."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache

from . import repair, sim
from .finder import Finding, daily, find, own_explanation
from .model import KEYS, LIST, NAMES, Observed, iso
from .scenarios import week_one, week_two

WEEKS = {1: week_one, 2: week_two}


def day_name(moment: datetime) -> str:
    return f"{moment:%A} {moment.day} {moment:%B}"


def short_date(moment: datetime) -> str:
    return f"{moment:%B} {moment.day}"


def clock(moment: datetime) -> str:
    hour = moment.hour % 12 or 12
    return f"{hour} {'AM' if moment.hour < 12 else 'PM'}"


def short_time(moment: datetime) -> str:
    return f"{moment:%a} {moment.day} {moment:%b}, {clock(moment)}"


def hours_words(minutes: int) -> str:
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d} min"


@lru_cache(maxsize=4)
def run(week: int):
    """The desk's work for one week. The same for every visitor, so done once."""
    scenario = WEEKS[week]()
    world = sim.simulate(scenario)
    obs = sim.observe(world)
    found = find(obs)
    return scenario, world, obs, found, repair.forecasts(obs, found)


def change_title(found: Finding, change: str) -> str:
    return next(c.title for c in found.candidates if c.change == change)


def change_date(obs: Observed, found: Finding, change: str) -> datetime:
    return obs.at(min(next(c.when for c in found.candidates if c.change == change).values()))


def headline(obs: Observed, found: Finding, ahead: list) -> str:
    n = len(found.failed)
    if found.verdict == "separate":
        return f"{n} separate faults: no change passes all three checks, so nobody is listed as next."
    if found.verdict == "cannot_tell":
        a, b = (change_title(found, c) for c in found.causes[:2])
        return (f"Two changes went out together. This data cannot tell them apart: {a.lower()} and {b.lower()}. "
                f"One cheap trial would: take the {b.lower()} back on one server with no customer on it.")
    cause = found.causes[0]
    cand = next(c for c in found.candidates if c.change == cause)
    text = (f"One fault, not {n}: the {cand.title.lower()} of {short_date(change_date(obs, found, cause))}. "
            f"It has reached {len(cand.when)} customers; {n} failed")
    now = obs.hour(obs.now)
    week = [f for f in ahead if f.middle is not None and f.middle < now + 7 * 24]
    if not ahead:
        return text + ". It hit at once, so there is nothing left to forecast."
    if not week:
        return text + ", and none of the others is forecast to fail this week."
    first = obs.at(int(week[0].middle))
    day = "today" if first.date() == obs.now.date() else f"on {first:%A}"
    return f"{text}, {len(week)} more will fail this week, the first {day} about {clock(first)}."


def inputs(week: int) -> dict:
    _, _, obs, _, _ = run(week)
    changes = obs.changes()
    return {
        "week": week,
        "today": day_name(obs.now),
        "customers": len(obs.customers),
        "measures": [NAMES[k] for k in KEYS],
        "days": obs.values.shape[2] // 24,
        "tickets": [{"name": obs.names[t.customer], "what": t.what, "opened": short_time(t.opened), "text": t.text}
                    for t in obs.tickets],
        "changes": [{"when": short_time(c.time), "title": c.title, "by": c.by, "name": obs.names[c.customer]}
                    for c in changes],
        "event_example": obs.events[-1],
    }


def _series(values, first: int) -> list[float]:
    """One figure a day, the day's highest, so that touching the limit shows."""
    return [round(float(values[i : i + 24].max()), 1) for i in range(first, values.size, 24)]


def drawing(obs: Observed, found: Finding, ahead: list) -> dict:
    cand = next(c for c in found.candidates if c.change == found.causes[0])
    first_day = max(0, min(cand.when.values()) // 24 - 5)
    first = first_day * 24
    bands = {f.customer: f for f in ahead}
    order = [*found.failed, *[f.customer for f in ahead]]
    order += [c for c in sorted(cand.when) if c not in order]
    lines = []
    for customer in order:
        values = obs.series(customer, found.measure)
        line = {"name": obs.names[customer], "failed": customer in found.failed, "values": _series(values, first),
                "from_change": cand.when[customer] // 24 - first_day,
                "fail_at": None, "fail_day": None, "low": None, "high": None}
        if customer in found.failed:
            hour = found.fail_hours[customer]
            peak = max(0, hour - 12) + int(values[max(0, hour - 12) : hour + 1].argmax())
            line["fail_at"] = round(float(values[peak]), 1)
            line["fail_day"] = peak // 24 - first_day
        if customer in bands:
            f = bands[customer]
            for name, band in (("low", f.low), ("high", f.high)):
                line[name] = [round(min(100.0, float(band[i : i + 24].max())), 1) for i in range(0, band.size, 24)]
        lines.append(line)
    days = len(lines[0]["values"])
    labels = [{"day": d, "text": f"{obs.at((first_day + d) * 24):%-d %b}"} for d in range(0, days + 14, 7)]
    return {"what": NAMES[found.measure], "days": days, "ahead": 14, "labels": labels, "lines": lines,
            "change_day": min(cand.when.values()) // 24 - first_day}


def table(obs: Observed, found: Finding, ahead: list, choice: str) -> list[dict]:
    rows = []
    for p in repair.plan(obs, found, ahead, choice):
        f = p.forecast
        if f.middle is None:
            span = "not within two weeks"
        else:
            latest = "later than two weeks" if f.latest is None else short_time(obs.at(int(f.latest)))
            earliest = short_time(obs.at(int(f.earliest)))
            span = f"about {earliest}" if earliest == latest else f"{earliest} to {latest}"
        if p.refused:
            runs, touches = "Not proposed", p.refused
        else:
            runs = short_time(obs.at(p.when))
            touches = f"About {p.open_cut:,} open connections are cut once"
            if p.raise_first:
                runs = f"Raise the limit of the list now, repair {runs}"
                buys = f", and that buys at least {p.raise_buys_hours:.0f} hours" if p.raise_buys_hours else ""
                touches = (f"Its list is full before its next quiet hour. The first step cuts nothing{buys}. "
                           f"Then about {p.open_cut:,} open connections are cut once")
            if p.fails_before:
                touches = f"It fails before this repair. {touches}"
        rows.append({"customer": p.customer, "name": obs.names[p.customer], "span": span, "runs": runs,
                     "touches": touches, "refused": bool(p.refused), "raise_first": p.raise_first,
                     "fails_before": p.fails_before})
    return rows


def choice_line(rows: list[dict], choice: str) -> str:
    refused = [r["name"] for r in rows if r["refused"]]
    late = [r["name"] for r in rows if r["fails_before"]]
    raised = [r["name"] for r in rows if r["raise_first"]]
    if choice == "quiet":
        text = "Nobody is cut in a busy hour. Quiet hours are chosen because this repair cuts connections, "
        text += "and somebody must be awake for it."
        if raised:
            text += f" All are reached in time except {', '.join(raised)}, which needs a smaller step first."
        if late:
            text += f" {', '.join(late)} still fails before the repair."
        return text
    if choice == "now":
        text = f"{len(rows) - len(refused)} repairs could run at once."
        return text + (f" {', '.join(refused)} is refused: it is in its busy hours." if refused else "")
    return ("Nobody is touched in a busy hour, but "
            + (f"{len(late)} fail before Saturday: {', '.join(late)}." if late else "nobody fails before it."))


def actions_for(obs: Observed, found: Finding, ahead: list, choice: str, customers: list[str],
                broken_first: bool = False) -> tuple:
    plan = {p.customer: p for p in repair.plan(obs, found, ahead, choice)}
    out = []
    for n, customer in enumerate(customers):
        p = plan[customer]
        if p.raise_first:
            out.append(sim.Action(customer, obs.hour(obs.now), "raise"))
        out.append(sim.Action(customer, p.when, "move", broken=broken_first and n == 0))
    return tuple(out)


def approval_order(obs: Observed, found: Finding, ahead: list, choice: str) -> list[str]:
    return [p.customer for p in repair.plan(obs, found, ahead, choice) if p.refused is None]


@lru_cache(maxsize=8)
def week_line(week: int, choice: str) -> dict:
    """The same simulated week run twice, same seed: nothing done, and every proposed repair approved."""
    scenario, world, obs, found, ahead = run(week)
    order = approval_order(obs, found, ahead, choice)
    repaired = sim.simulate(scenario, actions_for(obs, found, ahead, choice, order))
    now = obs.hour(obs.now)

    def failures(w) -> list[dict]:
        out = []
        for customer, hours in w.fail_hours.items():
            mine = [h for h in hours if now <= h < now + 7 * 24]
            if mine:
                out.append((mine[0], {
                    "name": obs.names[customer], "when": short_time(obs.at(mine[0])),
                    "seen": hours_words(scenario.detect_minutes.get(customer, 30)),
                    "over": hours_words(60 * scenario.resolve_hours.get(customer, 6)),
                }))
        return [row for _, row in sorted(out, key=lambda x: x[0])]

    return {"from": day_name(obs.now), "to": day_name(obs.now + timedelta(days=6)),
            "without": failures(world), "with": failures(repaired)}


def note(obs: Observed, found: Finding, ahead: list) -> str:
    cause = found.causes[0]
    cand = next(c for c in found.candidates if c.change == cause)
    look = next(x for x in cand.looks if x.measure == found.measure)
    now = obs.hour(obs.now)
    later = [f.earliest for f in ahead if f.middle is not None and f.middle >= now + 7 * 24]
    by = obs.at(int(min(later))) if later else obs.now + timedelta(days=7)
    spared = len(obs.customers) - len(cand.when)
    thing = "list of open connections" if found.measure == LIST else NAMES[found.measure]
    when = short_date(change_date(obs, found, cause))
    return (
        f"Since the {cand.title.lower()} of {when}, the {thing} on the servers that got it keeps filling up. "
        f"All {len(found.failed)} customers that failed got it first and stood at the limit when they failed, and "
        f"from that day the {thing} left its course on updated servers and not on the {spared} others "
        f"(chance of luck after {found.looked} looks: {100 * look.p_holm:.2g} in 100). "
        f"Please hold it back from the other {spared} customers today and give us a repaired version by "
        f"{day_name(by)}, the earliest the next failure after this week could come."
    )


def proof(obs: Observed, found: Finding) -> dict:
    n = len(found.failed)
    rows = []
    for cand in sorted(found.candidates, key=lambda c: (not c.passed, change_date(obs, found, c.change))):
        bent = [NAMES[m] for m in cand.bent]
        if not cand.comparable:
            bend = f"cannot be told: it reached {len(cand.when)} of {len(obs.customers)}, nobody to compare with"
        else:
            bend = f"yes: {', '.join(bent)}" if bent else "no"
        limit = f"yes: {', '.join(NAMES[m] for m in cand.passed)}" if cand.passed else "no"
        rows.append({"title": cand.title, "date": short_date(change_date(obs, found, cand.change)),
                     "reached": len(cand.when), "before": f"{cand.got_before} of {n}", "bend": bend, "limit": limit,
                     "named": cand.change in found.causes})
    last = [{"name": obs.names[c], "title": x.title, "date": short_date(x.time),
             "by": "the customer itself" if x.by == "customer" else "the service team"}
            for c, x in found.last_change.items()]
    return {"changes": rows, "last": last, "looked": found.looked,
            "compared": sum(c.comparable for c in found.candidates), "measures": len(KEYS)}


def against(obs: Observed, found: Finding) -> list[dict]:
    """For faults with no shared cause: what each one has against it."""
    out = []
    for ticket in obs.tickets:
        measure, change = own_explanation(obs, found, ticket.customer)
        if measure is None:
            text = "No measurement stands at a limit. The cause is not in this data."
        else:
            level = daily(obs.series(ticket.customer, measure)[None, :])
            text = f"Its {NAMES[measure]} stood at its limit"
            if level.size and change is not None:
                text += (f", and began to climb when the customer {change.title} on {short_date(change.time)}.")
            else:
                text += ". No change of its own explains the climb."
        out.append({"name": obs.names[ticket.customer], "what": ticket.what, "text": text})
    return out


def repair_run(week: int, choice: str, approved: list[str], broken_first: bool = False) -> dict:
    """What the simulated server of the last approved customer shows."""
    scenario, _, obs, found, ahead = run(week)
    actions = actions_for(obs, found, ahead, choice, approved, broken_first)
    world = sim.simulate(scenario, actions)
    customer = approved[-1]
    move = [a for a in actions if a.customer == customer and a.kind == "move"][-1]
    series = world.values[obs.row(customer), KEYS.index(found.measure)]
    first = min(obs.hour(obs.now), move.hour) - 48
    return {
        "customer": customer, "name": obs.names[customer], "at": short_time(obs.at(move.hour)),
        "fell": repair.fell(series, move.hour),
        "values": [round(float(v), 1) for v in series[first : move.hour + 13]],
        "repair_at": move.hour - first,
        "before": round(float(series[move.hour - 24 : move.hour].max()), 1),
        "after": round(float(series[move.hour + 1 : move.hour + 13].max()), 1),
    }


def result(week: int, choice: str) -> dict:
    _, _, obs, found, ahead = run(week)
    out = {"week": week, "verdict": found.verdict, "sentence": headline(obs, found, ahead),
           "proof": proof(obs, found), "now": iso(obs.now)}
    if found.verdict == "separate":
        out["against"] = against(obs, found)
    if found.verdict == "one" and ahead:
        rows = table(obs, found, ahead, choice)
        out |= {"drawing": drawing(obs, found, ahead), "rows": rows, "choice": choice,
                "choice_line": choice_line(rows, choice), "week_line": week_line(week, choice),
                "note": note(obs, found, ahead)}
    return out
