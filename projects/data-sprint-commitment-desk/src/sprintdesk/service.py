"""Puts the pieces together: causes from the files, a plan from the causes, and the reasons for the plan."""
import json
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import causes as tracing
from . import inputs, planner
from .inputs import InputError

SAMPLE = Path(__file__).with_name("sample")
FILES = ("manifest.json", "task_instances.csv", "oncall_log.csv", "closed_tickets.csv")
OTHER = "(not explained)"

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PersonIn(Strict):
    name: Name
    hours: float = Field(gt=0, le=12)
    skills: list[Name] = Field(max_length=10)
    off: list[date] = Field(default=[], max_length=60)
    lead: bool = False


class WorkIn(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,20}$")]
    kind: Literal["promise", "fix"]
    title: Name
    skill: Name
    hours: float = Field(gt=0, le=400)
    promised_to: str = Field(default="", max_length=80)
    due: date | None = None
    cost: float = Field(default=0, ge=0, le=1e7)
    cause: str | None = Field(default=None, max_length=200)
    removes: float = Field(default=0.9, gt=0, le=1)
    needs: list[str] = Field(default=[], max_length=5)
    pin: Literal["auto", "in", "out"] = "auto"
    owner: Name | None = None


class Sprint(Strict):
    start: date
    ahead: int = Field(ge=0, le=6)
    hour_cost: float = Field(ge=0, le=1000)
    team: list[PersonIn] = Field(min_length=1, max_length=8)
    work: list[WorkIn] = Field(min_length=1, max_length=14)


class Request(Strict):
    sprint: Sprint
    files: dict[str, str] | None = None  # None means the sample files


def sample() -> dict:
    return {"sprint": json.loads((SAMPLE / "sprint.json").read_text()),
            "files": {f: (SAMPLE / f).read_text() for f in FILES}}


def read_files(files: dict[str, str]):
    if missing := [f for f in FILES if not files.get(f)]:
        raise InputError(f"Still needed: {', '.join(missing)}.")
    try:
        manifest = json.loads(files["manifest.json"])
    except (ValueError, RecursionError):
        raise InputError("manifest.json is not valid JSON.") from None
    graph = inputs.parse_manifest(manifest)
    runs = inputs.parse_runs(files["task_instances.csv"], graph)
    oncall = inputs.parse_oncall(files["oncall_log.csv"])
    return graph, tracing.find_causes(graph, runs, oncall), inputs.parse_closed(files["closed_tickets.csv"]), runs


@lru_cache(maxsize=1)
def read_sample():
    return read_files(sample()["files"])


def check(s: Sprint) -> None:
    if s.start.weekday():
        raise InputError("The sprint has to start on a Monday.")
    if s.start.year > 9000:
        raise InputError("The sprint start is too far away.")
    names, ids = [p.name for p in s.team], [w.id for w in s.work]
    for what, values in (("Two people are called", names), ("Two pieces of work have the id", ids)):
        if twice := [v for v, n in Counter(values).items() if n > 1]:
            raise InputError(f"{what} {twice[0]}.")
    for w in s.work:
        if w.owner and w.owner not in names:
            raise InputError(f"{w.title}: {w.owner} is not on the team.")
        if bad := [n for n in w.needs if n not in ids or n == w.id]:
            raise InputError(f"{w.title}: needs {bad[0]}, which is not in the list.")
        if w.kind == "fix" and not w.cause:
            raise InputError(f"{w.title}: a fix has to name the task it repairs.")


def bad_sprint(found: tracing.Findings) -> float | None:
    """Repair hours in the worst past two weeks, over the average two weeks."""
    blocks = ((found.last - found.first).days + 1) // 14
    if blocks < 2:
        return None
    totals = [0.0] * blocks
    for by_night in [found.unexplained_by_night, *(c.by_night for c in found.causes.values())]:
        for night, hours in by_night.items():
            k = (found.last - night).days // 14
            if 0 <= k < blocks:
                totals[k] += hours
    return max(totals) * blocks / sum(totals) if sum(totals) else 1.0


def build_problem(s: Sprint, graph, found, closed) -> planner.Problem:
    per_sprint = 14 / ((found.last - found.first).days + 1)
    price = {d.name: d.late_cost for d in graph.deliveries}
    repairs = [planner.Repair(c.task, {w: h * per_sprint for w, h in c.handlers.items()},
                              sum(n * price[d] for d, n in c.late.items()) * per_sprint)
               for c in found.causes.values()]
    if found.unexplained or found.unexplained_late:
        repairs.append(planner.Repair(OTHER, {w: h * per_sprint for w, h in found.unexplained.items()},
                                      sum(n * price[d] for d, n in found.unexplained_late.items()) * per_sprint))
    items = [planner.Item(w.id, w.kind, w.skill.casefold(), w.hours * inputs.overrun(closed, w.skill.casefold()), w.cost, w.due,
                          (graph.match(w.cause) or w.cause) if w.cause else None, w.removes, tuple(w.needs),
                          w.pin, w.owner) for w in s.work]
    people = [planner.Person(p.name, p.hours, {k.casefold() for k in p.skills}, set(p.off), p.lead) for p in s.team]
    return planner.Problem(s.start, people, items, repairs, s.ahead, s.hour_cost)


def next_dates(p: planner.Problem, plan: planner.Plan, bad: float) -> dict[str, date]:
    """Plans the following sprint with what is left, and keeps only dates that survive a bad sprint."""
    left = []
    for i in p.items:
        if i.id not in plan.finish:
            needs = tuple(n for n in i.needs if n not in plan.finish)
            due = i.due if i.due and i.due > p.days[-1] + timedelta(days=2) else None
            left.append(replace(i, pin="auto", due=due, needs=needs))
    repairs = [replace(r, hours={w: h * p.share_left(plan.finish, r.cause) for w, h in r.hours.items()},
                       late_cost=r.late_cost * p.share_left(plan.finish, r.cause)) for r in p.repairs]
    if not left:
        return {}
    after = planner.Problem(p.start + timedelta(days=14), p.people, left, repairs, p.ahead, p.hour_cost)
    second = planner.solve(after)
    return {i: after.days[d] for i, d in planner.simulate(after, second.order, bad).items()}


def compute(req: Request) -> dict:
    s = req.sprint
    check(s)
    graph, found, closed, runs = read_sample() if req.files is None else read_files(req.files)
    p = build_problem(s, graph, found, closed)
    bad = bad_sprint(found)
    cheapest = planner.solve(p)
    plan = planner.steady(p, cheapest, bad) if bad else cheapest
    days: dict = {}
    planner.simulate(p, plan.order, trace=days)
    holds = planner.simulate(p, plan.order, bad) if bad else {}
    offered = next_dates(p, plan, bad or 1.0)
    titles = {w.id: w.title for w in s.work}

    # A sprint too crowded to search in full gets quicker comparisons, and the page says so.
    solved = [cheapest]

    def compare(other: planner.Problem) -> planner.Plan:
        solved.append(planner.solve(other, plan, planner.STEPS // (3 if cheapest.complete else 15)))
        return solved[-1]

    def versus(other: planner.Plan) -> dict:
        return {"extra": max(0, round(other.cost - cheapest.cost)), "out": [i for i in plan.finish if i not in other.finish],
                "in": [i for i in other.finish if i not in plan.finish]}

    work = []
    for w, item in zip(s.work, p.items, strict=True):
        row = w.model_dump(mode="json") | {
            "planned_hours": round(item.hours, 1), "overrun": round(item.hours / w.hours, 2),
            "in_plan": w.id in plan.finish, "matters": p.matters(item)}
        if w.id in plan.finish:
            row |= {"by": plan.owner[w.id], "done": p.days[plan.finish[w.id]].isoformat(),
                    "holds": (w.id in holds) if bad else None}
            if w.kind == "fix" and w.pin == "auto":
                row["without"] = versus(compare(planner.with_pin(p, w.id, "out")))
        else:
            row["next_date"] = offered[w.id].isoformat() if w.id in offered else None
            row["reason"] = why_out(p, plan, item, titles, compare, versus)
            if w.kind == "promise" and p.matters(item):
                row["message"] = message(s, p, plan, w, item, row, offered.get(w.id), bad)
        if w.kind == "fix":
            cause = next((r for r in p.repairs if r.cause == item.cause), None)
            row |= {"cause": item.cause, "saves_hours": round(sum(cause.hours.values()) * w.removes, 1) if cause else 0,
                    "saves_cost": round(cause.late_cost * w.removes) if cause else 0}
        work.append(row)

    no_fix = p
    for f in p.fixes:
        no_fix = planner.with_pin(no_fix, f, "out")
    nothing_fixed = compare(no_fix) if any(f in plan.finish for f in p.fixes) else plan
    repair = {n: sum(days[n, k]["repair"] for k in range(planner.DAYS)) for n in p.build}
    expected = {n: sum(p.load[r.cause][n][k] for r in p.repairs for k in range(planner.DAYS)) for n in p.build}
    promised = [i for i in p.items if i.kind == "promise" and p.matters(i)]
    return {
        "days": [d.isoformat() for d in p.days],
        "work": work,
        "people": [{"name": q.name, "lead": q.lead, "hours": q.hours, "skills": sorted(q.skills),
                    "build": round(sum(p.build[q.name]), 1), "repair": round(repair[q.name], 1),
                    "repair_if_nothing_fixed": round(expected[q.name], 1),
                    "days": [{k: ({i: round(h, 2) for i, h in v.items()} if k == "work" else round(v, 2))
                              for k, v in days[q.name, d].items()} | {"off": p.days[d] in q.off}
                             for d in range(planner.DAYS)]} for q in p.people],
        "causes": describe_causes(graph, found, p),
        "summary": {
            "promised": len(promised), "kept": sum(i.id in plan.finish for i in promised),
            "promised_hours": round(sum(i.hours for i in promised)),
            "estimated_hours": round(sum(w.hours for w, i in zip(s.work, p.items, strict=True) if i in promised)),
            "team_hours": round(sum(map(sum, p.build.values()))), "repair_hours": round(sum(expected.values())),
            "repair_hours_planned": round(sum(repair.values())), "cost": round(plan.cost),
            "bad_sprint": round(bad, 2) if bad else None, "unmet": plan.unmet, "complete": all(x.complete for x in solved),
            "nothing_fixed": {"cost": round(nothing_fixed.cost),
                              "kept": sum(i.id in nothing_fixed.finish for i in promised)},
        },
        "history": {"first": found.first.isoformat(), "last": found.last.isoformat(), "rows": len(runs.tries),
                    "ignored": runs.ignored, "outside_hours": round(found.outside, 1),
                    "log_starts_late": found.log_first.isoformat()
                    if found.log_first and (found.log_first - found.first).days >= 14 else None,
                    "nights": (found.last - found.first).days + 1, "logged_hours": round(sum(c.hours for c in found.causes.values())
                                                                   + sum(found.unexplained.values()), 1),
                    "unexplained_hours": round(sum(found.unexplained.values()), 1)},
        "tasks": sorted(graph.parents),
    }


def long_day(d: date) -> str:
    return f"{d:%A}, {d:%B} {d.day}"


def message(s: Sprint, p, plan, w: WorkIn, item, row: dict, offered: date | None, bad: float | None) -> str:
    """What to tell the person whose work moves. It never names an engineer."""
    by_id = {x.id: x for x in s.work}
    was = f"on {long_day(w.due)}" if w.due else "in this sprint"
    team, repair = sum(map(sum, p.build.values())), sum(sum(r.hours.values()) for r in p.repairs)
    fixes = [by_id[i].title for i in plan.finish if by_id[i].kind == "fix"]
    lines = [f"Hi {w.promised_to or 'all'},", f"\"{w.title}\" will not be ready {was}.",
             (f"It needs about {item.hours:.0f} hours. The team has {team:.0f} hours this sprint, and at the rate of recent "
             f"weeks about {repair:.0f} of them go to repairing the nightly load.")]
    if fixes:
        lines.append(f"We are fixing the causes first: {'; '.join(fixes)}.")
    kept = [by_id[i] for i in row["reason"].get("out", []) if by_id[i].kind == "promise"]
    if kept:
        names = " and ".join(f"\"{k.title}\"" + (f" ({k.promised_to})" if k.promised_to else "") for k in kept)
        lines.append(f"Keeping your date would have moved {names}" +
                     (", which would cost more to miss." if row["reason"]["extra"] > 0 else "."))
    if offered:
        lines.append(f"The new date is {long_day(offered)}." +
                     (" It still holds if repairs take as long as in our worst recent two weeks." if bad else ""))
    else:
        lines.append("I do not have a date I would stand behind yet. You will have one from me on "
                     f"{long_day(s.start + timedelta(days=14))}.")
    lines.append("If this breaks something on your side, tell me today and we will look at the trade again.")
    return "\n\n".join(lines)


def why_out(p: planner.Problem, plan: planner.Plan, item: planner.Item, titles: dict, compare, versus) -> dict:
    if item.pin == "out":
        return {"kind": "left_out", "text": "You left this out."}
    able = [q for q in p.people if item.skill in q.skills and item.owner in (None, q.name)]
    if not able:
        who = f"{item.owner} does not have" if item.owner else "Nobody on the team has"
        return {"kind": "skill", "text": f"{who} the skill {item.skill}."}
    if not p.matters(item):
        return {"kind": "later", "text": "Due after this sprint, so waiting costs nothing yet."}
    if item.kind == "fix" and item.pin == "auto":
        cause = next((r for r in p.repairs if r.cause == item.cause), None)
        if not cause:
            return {"kind": "no_cause", "text": f"The run history shows no trouble that starts at {item.cause}."}
        forced = compare(planner.with_pin(p, item.id, "in"))
        gives = sum(cause.hours.values()) * item.removes
        text = f"Takes {item.hours:.0f} h and gives back {gives:.1f} h a sprint."
        return {"kind": "trade", "text": text} | ({} if forced.unmet else versus(forced))
    forced = plan if item.pin == "in" else compare(planner.with_pin(p, item.id, "in"))
    if item.id in forced.unmet:
        blocked = [titles[n] for n in item.needs if n not in plan.finish]
        if blocked:
            return {"kind": "blocked", "text": f"Waits for {blocked[0]}, which is not in the plan."}
        date_text = p.days[p.due[item.id]] if p.due[item.id] >= 0 else None
        if date_text is None:
            return {"kind": "past", "text": "Its date is before the sprint starts."}
        return {"kind": "impossible", "text": f"Needs {item.hours:.0f} h. Nobody with the skill {item.skill} has that "
                                              f"free by {date_text:%b} {date_text.day}, with the other must-do work kept."}
    if broken := [titles[i] for i in forced.unmet if i not in plan.unmet]:
        return {"kind": "must", "text": f"Fits only if your must-do \"{broken[0]}\" moves."}
    return {"kind": "trade", "text": ""} | versus(forced)


def describe_causes(graph, found, p) -> list[dict]:
    per_sprint = 14 / ((found.last - found.first).days + 1)
    label = {d.name: d.label for d in graph.deliveries}
    out = []
    for c in found.causes.values():
        repair = next(r for r in p.repairs if r.cause == c.task)
        out.append({
            "task": c.task, "hours": round(c.hours * per_sprint, 1), "total_hours": round(c.hours, 1),
            "logged_as": [[t, round(h, 1)] for t, h in c.logged_as.most_common()],
            "handlers": [[w, round(h, 1)] for w, h in c.handlers.most_common()],
            "late": [[label[d], round(n, 1)] for d, n in c.late.most_common()],
            "late_cost": round(repair.late_cost), "healed": found.healed[c.task],
            "fixes": [f.id for f in p.fixes.values() if f.cause == c.task],
            "incidents": [describe_night(graph, found, c.task, i) for i in c.incidents]})
    return sorted(out, key=lambda c: (-(c["hours"] * p.hour_cost + c["late_cost"]), c["task"]))


def describe_night(graph, found, root: str, i: tracing.Incident) -> dict:
    """The chain from the cause to what people saw, with that night's times."""
    night = found.nights[i.night]
    shown = {graph.match(e["task"]) for e in i.logged} or {d.parents[0] for d in graph.deliveries if d.label in i.late}
    line = {root} | {t for t in night if root in graph.ancestors(t)
                     and any(t == s or t in graph.ancestors(s) for s in shown if s)}
    chain = sorted((night[t] for t in line if t in night),
                   key=lambda r: (len(graph.ancestors(r["task"])), r["ended"] is None, r["task"]))
    return {"night": i.night.isoformat(), "how": i.how,
            "late": [{"label": d.label, "due": d.deadline.strftime("%H:%M")} for d in graph.deliveries if d.label in i.late],
            "logged": [{"task": e["task"], "engineer": e["engineer"], "hours": round(e["hours"], 2)} for e in i.logged],
            "chain": [{"task": r["task"], "started": r["started"].strftime("%H:%M") if r["started"] else None,
                       "ended": r["ended"].strftime("%H:%M") if r["ended"] else None, "failures": r["failures"],
                       "minutes": round(r["minutes"]) if r["minutes"] is not None else None,
                       "usual": round(r["usual_minutes"]) if r["usual_minutes"] is not None else None}
                      for r in chain]}
