"""Turns exact plans into what a lead needs: who can go, what slips, why each change, which call to make."""

import time
from dataclasses import asdict

from .model import CHECKS, HELD_DAY, SKILL_NAMES, Check, Territory
from .solver import Plan, Planner
from .tables import day_label

TIME_LIMIT = 6.0


def money(x: float) -> str:
    return f"${x:,.0f}"


def moment(half: int) -> str:
    """The end of a half day in words: 8 is Thursday evening, 7 is Thursday noon."""
    return day_label((half + 1) // 2) + (" noon" if half % 2 else "")


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def reading(c: Check) -> str:
    unit = CHECKS[c.kind][1]
    unit = f" {unit}" if unit else ""
    if c.kind in ("guarding", "parts"):
        return "done" if c.ok else "not yet"
    if CHECKS[c.kind][2]:
        return f"{c.have:g}{unit}, allowed {c.limit:g}{unit} of {c.need:g}{unit} rated"
    if c.kind == "io":
        return f"{c.have:g} of {c.need:g}"
    return f"{c.have:g}{unit}, needs {c.need:g}{unit}"


ASK = {
    "air": "Raise the air at the drop: it reads {have:g} psi and the cell needs {need:g} psi",
    "dc24": "Fit a bigger 24 V supply or move loads off it: {have:g} A is drawn, {limit:g} A is allowed on {need:g} A",
    "payload": "Take weight off the gripper or shorten the reach: {have:g} kg is carried, {limit:g} kg is allowed",
    "io": "Finish the I/O test with the PLC: {have:g} of {need:g} signals are proven",
    "guarding": "Get the guarding and scanner in place",
    "parts": "Get real production parts to the cell",
}


def default_focus(t: Territory) -> str:
    """The started job in trouble that costs most per day; without one, the job that costs most per day."""
    return max(t.jobs, key=lambda j: (bool(j.trouble and j.started), bool(j.trouble), j.late_cost)).id


def late_days(t: Territory, plan: Plan) -> dict[str, int]:
    return {j.id: HELD_DAY - j.due if j.id in plan.held else plan.bookings[j.id].days_late for j in t.jobs}


def slips(t: Territory, plan: Plan, than: Plan, skip: str = "") -> str:
    """Which jobs, apart from `skip`, end later than in the other plan."""
    a, b = late_days(t, plan), late_days(t, than)
    out = []
    for j in t.jobs:
        if j.id != skip and a[j.id] > b[j.id]:
            n = a[j.id]
            out.append(f"{j.id} is not staffed" if j.id in plan.held else f"{j.id} ends {n} day{'s' * (n != 1)} late")
    return _and(out) if out else ""


def _with_job(t: Territory, job_id: str, **change) -> Territory:
    return t.model_copy(update={"jobs": [j.model_copy(update=change) if j.id == job_id else j for j in t.jobs]})


def _fixed_today(t: Territory, job, kinds: set[str]) -> Territory:
    checks = [c.model_copy(update={"have": c.limit}) if c.kind in kinds else c for c in job.checks]
    return _with_job(t, job.id, checks=checks)


def _problem(p: Planner) -> str:
    names = {x.name: i for i, x in enumerate(p.t.people)}
    pinned = [(i, j) for i, j in enumerate(p.t.jobs) if j.pin and j.pin != "hold"]
    for i, j in pinned:
        why = p.why_not(names[j.pin], i)
        if why:
            return f"{j.id} is pinned to {j.pin}, who cannot take it. {why}."
    return f"The pins on {_and([j.id for _, j in pinned])} do not fit together in ten days."


def _candidates(p: Planner, focus: int, best: Plan) -> tuple[list[dict], dict[str, Plan]]:
    t, rows, plans = p.t, [], {}
    job = t.jobs[focus]
    for i, person in enumerate([*t.people, None]):
        who = i if person else -1
        name = person.name if person else "hold"
        row = {"person": name, "manager": bool(person and person.manager), "booked": job.booked == name,
               "why_not": p.why_not(i, focus) if person else ""}
        plan = None
        if not row["why_not"]:
            if job.pin and job.pin != name:
                row["why_not"] = f"You pinned {job.id} to {'nobody' if job.pin == 'hold' else job.pin}"
            else:
                plan = p.solve({focus: {who}})
                if plan is None:
                    row["why_not"] = "Clashes with the other pins"
        if plan:
            plans[name] = plan
            b = plan.bookings.get(job.id)
            row |= {"cost": plan.cost, "extra": plan.cost - best.cost, "your_hours": plan.manager_hours,
                    "done": moment(b.end) if b else "not in these two weeks",
                    "days_late": b.days_late if b else HELD_DAY - job.due,
                    "coached": [SKILL_NAMES[s] for s in b.coached] if b else [],
                    "slips": slips(t, plan, best, skip=job.id),
                    "swaps": [f"{x.person} takes {j.id}" for j in t.jobs if j.id != job.id
                              and (x := plan.bookings.get(j.id)) and j.booked and x.person != j.booked]}
        rows.append(row)
    rows.sort(key=lambda r: (bool(r["why_not"]), r.get("cost", 0)))
    return rows, plans


def _moves(p: Planner, plan: Plan, only: dict, deadline: float) -> list[dict]:
    t, out = p.t, []
    names = {x.name: i for i, x in enumerate(t.people)}
    for i, j in enumerate(t.jobs):
        now = plan.bookings[j.id].person if j.id in plan.bookings else None
        if j.booked is None or now == j.booked:
            continue
        move = {"job": j.id, "site": j.site, "from": j.booked, "to": now, "extra": 0}
        why = p.why_not(names[j.booked], i)
        if p.ready[i] is None:
            move["reason"] = "Nobody should travel yet: the site is not ready and the fix has no date."
        elif why:
            move["reason"] = f"{j.booked} cannot {'finish' if j.started else 'take'} it: {why}."
        elif j.pin or i in only:
            move["reason"] = "This is your choice."
        elif time.monotonic() > deadline:
            move["reason"] = "Not worked out: too many combinations for the time allowed."
        else:
            kept = p.solve({**only, i: {names[j.booked]}})
            if kept is None:
                move["reason"] = f"Leaving {j.booked} on it does not fit with the rest of the plan."
            else:
                move["extra"] = kept.cost - plan.cost
                lost = slips(t, kept, plan)
                move["reason"] = f"Leaving {j.booked} on it costs {money(move['extra'])} more" + (
                    f": {lost}." if lost else " in trips, changes and your hours.")
        out.append(move)
    return out


def _jobs(p: Planner, plan: Plan) -> list[dict]:
    out = []
    for i, j in enumerate(p.t.jobs):
        b, ready = plan.bookings.get(j.id), p.ready[i]
        note = ""
        if b is None:
            failing = [CHECKS[c.kind][0].lower() for c in j.checks if not c.ok and c.fixed_by is None]
            if j.pin == "hold":
                note = "Held by you."
            elif ready is None:
                note = f"Do not book the trip: {_and(failing)}, with no date for the fix."
            else:
                able = [x.name for k, x in enumerate(p.t.people) if not p.why_not(k, i)]
                note = (f"Nobody has room for it. {_and(able)} could do it, but the plan needs them elsewhere."
                        if able else "Nobody on the team can take it as it stands.")
        elif b.days_late:
            person = next(k for k, x in enumerate(p.t.people) if x.name == b.person)
            halves = p.fits[person][i].halves
            if (ready + halves + 1) // 2 > j.due:
                note = f"The site is ready {day_label(ready // 2 + 1)} and the work takes {halves / 2:g} days."
            elif b.start > ready:
                note = f"{b.person} gets there {day_label(b.start // 2 + 1)}."
        checks = [{"kind": c.kind, "label": CHECKS[c.kind][0], "ok": c.ok, "reading": reading(c)} for c in j.checks]
        out.append({"id": j.id, "ready": None if ready is None else day_label(ready // 2 + 1), "ready_half": ready,
                    "checks": checks, "note": note, "due": day_label(j.due),
                    "work_days": sum(k.days for k in j.tasks)})
    return out


def _calls(p: Planner, plan: Plan, only: dict, deadline: float) -> list[dict]:
    """Customers to ring: a site that is not ready, with what an early fix is worth."""
    out = []
    for i, j in enumerate(p.t.jobs):
        failing = [c for c in j.checks if not c.ok]
        if not failing or j.pin == "hold" or -1 in only.get(i, ()):
            continue
        saves = None
        if time.monotonic() < deadline:
            better = Planner(_fixed_today(p.t, j, {c.kind for c in failing})).solve(only)
            saves = plan.cost - better.cost
        dates = [c.fixed_by for c in failing]
        promised = "no date yet" if None in dates else f"promised for {day_label(max(dates))}"
        ask = ". ".join(ASK[c.kind].format(have=c.have, need=c.need, limit=c.limit) for c in failing)
        out.append({"job": j.id, "site": j.site, "ask": ask + ".", "promised": promised, "saves": saves})
    out.sort(key=lambda c: -(c["saves"] or 0))
    return out


def _load(p: Planner, plan: Plan) -> list[dict]:
    out = []
    for i, x in enumerate(p.t.people):
        mine = sorted((b for b in plan.bookings.values() if b.person == x.name), key=lambda b: b.start)
        ids = {j.id: n for n, j in enumerate(p.t.jobs)}
        run = p.replay(i, [ids[b.job] for b in mine])
        free = (len(p.open[i]) - run["busy"]) / 2
        out.append({"person": x.name, "recent_hours": x.recent_hours, "field_days": run["busy"] / 2,
                    "nights": sum(p.nights(i, ids[b.job]) for b in mine), "free_days": free,
                    "must_free": p.free_days[i], "coached_hours": sum(b.coach_hours for b in mine),
                    "home": moment(run["home"]) if mine else ""})
    return out


def _notes(p: Planner, plan: Plan, calls: list[dict]) -> list[dict]:
    """One message for each engineer, then one for each customer whose date or engineer changes."""
    t, jobs, out = p.t, {j.id: j for j in p.t.jobs}, []
    ready = {j.id: r for j, r in zip(t.jobs, p.ready, strict=True)}
    for x in t.people:
        mine = sorted((b for b in plan.bookings.values() if b.person == x.name), key=lambda b: b.start)
        lines = []
        for b in mine:
            j = jobs[b.job]
            line = f"- {j.id} {j.site}, {j.city}: {j.work}. On site {day_label(b.start // 2 + 1)}, done {moment(b.end)}."
            if b.travel_start < b.start:
                line += f" Travel {day_label(b.travel_start // 2 + 1)}."
            if j.started and j.booked and j.booked != x.name:
                line += f" Take over from {j.booked}: half a day for the handover."
            if b.coached:
                line += (f" {_and([SKILL_NAMES[s] for s in b.coached])} is one level above you: "
                         f"{b.coach_hours} h with me are set aside.")
            if ready[j.id]:
                line += f" Do not travel before the site confirms it is ready ({day_label(ready[j.id] // 2 + 1)})."
            lines.append(line)
            lines += [f"    {k.note}" for k in j.tasks if k.note]
        if x.manager:
            lines += [f"- Coach {b.person} on {b.job}: {_and([SKILL_NAMES[s] for s in b.coached])}, {b.coach_hours} h."
                      for b in plan.bookings.values() if b.coached]
        rest = p.free_days[t.people.index(x)]
        if rest:
            lines.append(f"- Keep {rest} day{'s' * (rest > 1)} free: you averaged {x.recent_hours:g} h a week.")
        out.append({"to": x.name, "text": "\n".join(lines) or "- Nothing booked in these two weeks."})
    ask = {c["job"]: c for c in calls}
    for j in t.jobs:
        b, lines = plan.bookings.get(j.id), []
        if b and b.days_late:
            lines.append(f"- We finish {moment(b.end)}, not {day_label(j.due)}.")
        if not b:
            lines.append("- We are not sending anyone in these two weeks.")
        if b and j.started and j.booked and b.person != j.booked:
            lines.append(f"- {b.person} takes over from {j.booked} on {day_label(b.start // 2 + 1)}.")
        elif b and j.booked and b.person != j.booked:
            lines.append(f"- {b.person} comes instead of {j.booked}, on {day_label(b.start // 2 + 1)}.")
        if j.id in ask:
            after = "" if not b and ask[j.id]["promised"] != "no date yet" else ("We need a date for this before we book the trip." if ask[j.id]["promised"] == "no date yet" else
                     f"You {ask[j.id]['promised']}. We come after it is done.".replace("promised for", "promised this for"))
            lines.append(f"- {ask[j.id]['ask']} {after}".rstrip())
        if lines:
            out.append({"to": f"{j.site} ({j.id})", "text": "\n".join(lines)})
    return out


def advise(t: Territory, focus: str | None = None, who: str | None = None) -> dict:
    p = Planner(t)
    ids = [j.id for j in t.jobs]
    focus = focus or default_focus(t)
    if focus not in ids:
        raise ValueError(f"There is no job {focus!r}.")
    at = ids.index(focus)
    best = p.solve()
    if best is None:
        return {"focus": focus, "plan": None, "problem": _problem(p)}
    deadline = time.monotonic() + TIME_LIMIT
    rows, plans = _candidates(p, at, best)
    best_name = best.bookings[focus].person if focus in best.bookings else "hold"
    chosen = who or best_name
    if chosen not in plans:
        row = next((r for r in rows if r["person"] == chosen), None)
        raise ValueError(f"{chosen} cannot take {focus}. {row['why_not']}." if row else f"{chosen!r} is not in the team.")
    names = {x.name: i for i, x in enumerate(t.people)} | {"hold": -1}
    only = {at: {names[chosen]}} if chosen != best_name else {}
    plan = plans[chosen]
    asis = p.solve({i: {names[j.booked], -1} if j.booked else {-1} for i, j in enumerate(t.jobs)})
    calls = _calls(p, plan, only, deadline)
    return {
        "focus": focus, "best": best_name, "chosen": chosen, "problem": "",
        "candidates": rows,
        "plan": asdict(plan), "best_plan": asdict(best),
        "as_booked": {"cost": asis.cost, "held": asis.held, "late": late_days(t, asis)},
        "moves": _moves(p, plan, only, deadline),
        "jobs": _jobs(p, plan), "calls": calls, "load": _load(p, plan), "notes": _notes(p, plan, calls),
    }


def levers(t: Territory) -> dict:
    """Solves the two weeks again with one thing changed at a time and ranks what saves money."""
    deadline = time.monotonic() + TIME_LIMIT
    base = Planner(t).solve()
    if base is None:
        return {"rows": [], "complete": True, "tried": 0}
    trials: list[tuple[str, str, Territory]] = []
    for j in t.jobs:
        for c in j.checks:
            if not c.ok:
                trials.append(("Site", f"{j.id}: {CHECKS[c.kind][0].lower()} put right today",
                               _fixed_today(t, j, {c.kind})))
    if any(x.manager for x in t.people):
        more = t.policy.manager_hours + 8
        if more <= 80:
            trials.append(("Your time", "One more day of yours in the field or coaching",
                           t.model_copy(update={"policy": t.policy.model_copy(update={"manager_hours": more})})))
    wanted = {}
    for j in t.jobs:
        for k in j.tasks:
            wanted[k.skill] = max(wanted.get(k.skill, 0), k.level)
    for x in t.people:
        for skill, top in wanted.items():
            level = x.skills.get(skill, 0)
            if level < top and not x.manager:
                raised = x.model_copy(update={"skills": {**x.skills, skill: level + 1}})
                people = [raised if y is x else y for y in t.people]
                trials.append(("Training", f"{x.name} signed off for {SKILL_NAMES[skill]} {level + 1}",
                               t.model_copy(update={"people": people})))
    rows, tried = [], 0
    for kind, what, changed in trials:
        if time.monotonic() > deadline:
            break
        tried += 1
        plan = Planner(changed).solve()
        if plan and base.cost - plan.cost > 0:
            better = slips(t, base, plan)
            rows.append({"kind": kind, "what": what, "saves": base.cost - plan.cost,
                         "then": f"Without it, {better}." if better else "Fewer trips, changes or hours of yours."})
    rows.sort(key=lambda r: -r["saves"])
    return {"rows": rows, "complete": tried == len(trials), "tried": tried}
