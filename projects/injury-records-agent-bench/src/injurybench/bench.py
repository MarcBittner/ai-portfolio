"""Runs a version against each thing that can go wrong at each step, and judges the ending, not the steps."""
from .agent import work
from .case import Case, Fault, Scenario, Version
from .world import StoodStill, WorkerStopped, World, money, right_letter

IN_USE = Version(unclear="again", restart="log", facts="once", approval="case")
FAULTS = ["lost_before", "answer_lost", "stopped_before", "stopped_after", "accident_date", "new_provider", "bill", "withdrawn"]


def moments(case: Case) -> list[dict]:
    return [*({"id": f"ask:{i}", "name": f"Ask {p.name}", "how": p.channel} for i, p in enumerate(case.providers)),
            {"id": "draft", "name": "Draft the letter", "how": "agent"},
            {"id": "approval", "name": "Attorney approves", "how": "person"},
            {"id": "send", "name": "Send the demand letter", "how": "insurer"}]


def cells(case: Case) -> list[Scenario]:
    """Drafting happens inside the agent, so no answer can get lost there."""
    return [Scenario(kind=k, moment=m["id"]) for k in FAULTS for m in moments(case)
            if not (k in ("lost_before", "answer_lost") and m["id"] == "draft")
            and not (k == "bill" and not any(p.visits for p in case.providers))]


def simulate(case: Case, version: Version, scenario: Scenario) -> dict:
    world, log, still = World(case, scenario), {}, False
    while True:
        try:
            work(world, version, log)
        except WorkerStopped:
            if version.restart == "over":
                log = {}
                world.say("system", "A new worker starts the case from the beginning.")
            else:
                world.say("system", "A new worker reads the log and goes on.")
            continue
        except StoodStill:
            still = True
        break
    problems = judge(world, still)
    if problems:
        ending = "wrong"
    else:
        ending = "person" if world.told_person or world.called_provider else "right"
    return {"ending": ending, "problems": problems, "lines": world.lines, "days": world.day, "calls": world.calls,
            "person_minutes": world.minutes, "letter": world.letters[-1]["letter"] if world.letters else None,
            "right_total": right_letter(world.case)["total"]}


def judge(w: World, still: bool) -> list[str]:
    out = []
    late = [s["what"] for s in w.sent if s["late"]]
    if late:
        out.append(f"{len(late)} thing{'s' if len(late) > 1 else ''} went out after the client withdrew: {', '.join(late)}.")
    if w.withdrawn_at is not None:
        if not late and not w.told_person:
            out.append("The client withdrew and no person was told.")
        return out
    asked = [(a["name"], a["since"]) for a in w.asks]
    for name, since in dict.fromkeys(asked):
        n = asked.count((name, since))
        if n > 1:
            out.append(f"{name} was asked {'twice' if n == 2 else f'{n} times'} for the same records.")
    never = [p.name for p in w.case.providers if (p.name, w.case.accident) not in asked]
    if still:
        why = f"{', '.join(never)} never got the request" if never else (
            "the attorney never got the question" if not w.approvals else "nothing was on its way")
        out.append(f"The case stood still: {why}.")
        return out
    if not w.letters:
        out.append("The demand letter never reached the insurer.")
        return out
    if len(w.letters) > 1:
        out.append(f"The insurer got {len(w.letters)} demand letters.")
    right, last = right_letter(w.case), w.letters[-1]
    if last["letter"]["total"] != right["total"]:
        out.append(f"The letter asks for {money(last['letter']['total'])}. "
                   f"The bills since the accident come to {money(right['total'])}.")
    elif last["letter"] != right:
        out.append("The letter names an accident date or bills that are no longer right.")
    if never:
        out.append(f"No request for records since the right accident date went to {' and '.join(never)}.")
    if not last["approved"]:
        out.append("The attorney approved a different letter. This one nobody approved.")
    return out


def _count(runs) -> dict:
    n = len(runs)
    return {"runs": n, **{e: sum(r["ending"] == e for r in runs) for e in ("right", "person", "wrong")},
            "calls": round(sum(r["calls"] for r in runs) / n, 1), "minutes": round(sum(r["person_minutes"] for r in runs) / n, 1)}


def pairs(case: Case, version: Version) -> dict:
    """A system fault and a change of the case in the same run, each at each step."""
    single = cells(case)
    faults = [Fault(kind=c.kind, moment=c.moment) for c in single if c.kind in FAULTS[:4]]
    runs = [c.model_copy(update={"also": f}) for f in faults for c in single if c.kind in FAULTS[4:]]
    bad = [s for s in runs if simulate(case, version, s)["ending"] == "wrong"]
    return {"runs": len(runs), "wrong": len(bad), "first": bad[0] if bad else None}


def bench(case: Case, in_use: Version, test: Version, notes: list[Scenario]) -> dict:
    grid, extra, a_runs, b_runs = [], [], [], []
    for s in (*cells(case), *notes):
        a, b = simulate(case, in_use, s), simulate(case, test, s)
        a_runs.append(a)
        b_runs.append(b)
        change = "fixes" if a["ending"] == "wrong" != b["ending"] else "breaks" if b["ending"] == "wrong" != a["ending"] else ""
        row = {"kind": s.kind, "moment": s.moment, "in_use": a["ending"], "test": b["ending"], "change": change}
        if s.kind:
            grid.append(row)
        else:
            extra.append({**row, "title": s.title})
    done = _count(b_runs)
    # Two things at once only matter for a version that survives one.
    both = None if done["wrong"] else pairs(case, test)
    return {"moments": moments(case), "kinds": FAULTS, "cells": grid, "notes": extra, "in_use": _count(a_runs), "test": done,
            "pairs": both, "release": both is not None and both["wrong"] == 0}
