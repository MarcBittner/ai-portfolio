"""Turns a trade into the new plan, the note to leadership and the date changes for the work tracker."""
import csv
import io
from datetime import date

from .advice import apply_moves, coverage, made_later, missed, request_of, steps
from .engine import day_text, listed, plural, run, workdays
from .model import Pairing, Partner, Plan, Scenario


class Refused(ValueError):
    pass


def cell(value: str) -> str:
    """A leading apostrophe stops a spreadsheet from running a title as a formula."""
    return "'" + value if value[:1] in "=+-@\t\r" else value


def changes_csv(items) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(["ID", "Work Item Type", "Title", "Target Date"])
    for i in items:
        # Without an ID, the tracker creates the item.
        w.writerow([i.id if i.id.isdigit() else "", "Feature", cell(i.title), i.due.isoformat()])
    return out.getvalue()


def risks(plan: Plan, result: dict) -> list[str]:
    days, out = workdays(plan), []
    for i in result["items"]:
        if i["fixed"] and i["status"] == "held":
            ship, due = date.fromisoformat(i["ship"]), date.fromisoformat(i["due"])
            slack = sum(ship < d <= due for d in days)
            if slack <= 2 and due <= days[-1]:
                out.append(f"{i['title']} has {plural(slack, 'working day')} of slack before its fixed date.")
    names, titles = {p.id: p.name for p in plan.people}, {i.id: i.title for i in plan.items}
    worst = max(coverage(plan)["people"], key=lambda p: (p["fixed"], len(p["breaks"])))
    if worst["breaks"]:
        broken = listed([titles[b] for b in worst["breaks"]])
        out.append(f"If {names[worst['id']]} is away for two weeks from Monday, this breaks: {broken}.")
    return out


def decline(plan: Plan) -> dict:
    request = request_of(plan)
    if not request:
        raise Refused("There is no request to say no to.")
    before = run(plan, Scenario.of(plan, with_request=False))
    was = {i["id"]: i["ship"] for i in before["items"]}
    broken = made_later(before, run(plan, Scenario.of(plan)))
    rest = plan.model_copy(update={"items": [i for i in plan.items if i.id != request.id],
                                   "partners": [p for p in plan.partners if p.item != request.id]})
    lines = [f"Decision for the week of {day_text(plan.start)} {plan.start.year}", "",
             f"We say no to {request.title}{_for(request)} by {day_text(request.due)}."]
    if broken:
        lines += ["", "Saying yes as asked would have moved:"]
        lines += [f"- {i['title']}: from {_day(was[i['id']])} to {_day(i['ship'])}, promised {_day(i['due'])}."
                  if i["ship"] else f"- {i['title']}: no ship date left." for i in broken]
    lines += ["", "All other work goes on as planned."]
    return {"plan": rest.model_dump(mode="json"), "note": "\n".join(lines), "csv": changes_csv([]), "changed": 0}


def _for(request) -> str:
    return f" for {request.asked_by}" if request.asked_by else ""


def _tell(item) -> str:
    return f" Tell {item.asked_by}." if item.asked_by else ""


def _day(iso: str) -> str:
    return day_text(date.fromisoformat(iso))


def commit(plan: Plan, moves, accepted_by: str) -> dict:
    sc = apply_moves(plan, Scenario.of(plan), moves)
    result = run(plan, sc)
    late = missed(result)
    stuck = [i["title"] for i in late if not i["ship"]]
    if stuck:
        raise Refused(f"{listed(stuck)}: no ship date. Pause it or fix who can do and approve the work first.")
    fixed = [i for i in late if i["fixed"]]
    if fixed and not accepted_by:
        raise Refused(f"{listed([i['title'] for i in fixed])} would miss a fixed date. "
                      "Name who accepts that, or choose another trade.")

    request = request_of(plan)
    by_id, outcome = {i.id: i for i in plan.items}, {i["id"]: i for i in result["items"]}
    items, redated = [], []
    for iid in sc.order:
        i, now = by_id[iid], outcome[iid]
        update = {"state": "paused" if iid in sc.paused else "committed"}
        if now["status"] == "late" and not i.fixed:
            update["due"] = date.fromisoformat(now["ship"])
            redated.append(iid)
        items.append(i.model_copy(update=update))
    new = plan.model_copy(update={
        "items": items,
        "pairings": [Pairing(discipline=d, mentor=m, learner=x) for d, m, x in sc.pairings],
        "partners": [Partner(item=i, discipline=d) for i, d in sorted(sc.partners)]})

    lines = [f"Decision for the week of {day_text(plan.start)} {plan.start.year}", ""]
    if request:
        own = outcome[request.id]
        lines.append(f"We say yes to {request.title}{_for(request)}. It ships {_day(own['ship'])}. "
                     f"It was asked for by {day_text(request.due)}." if own["ship"] else
                     f"We say yes to {request.title}{_for(request)}. It ships after this 12 week plan.")
    else:
        lines.append("We changed the plan to protect the dates we promised.")
    lines += ["", "What we do to make room:", *([f"- {s}." for s in steps(plan, moves)] or ["- Nothing."])]
    newly_paused = sc.paused - {i.id for i in plan.items if i.state == "paused"}
    moved = [f"- {by_id[i].title}: from {day_text(by_id[i].due)} to {_day(outcome[i]['ship'])}.{_tell(by_id[i])}"
             for i in redated if not request or i != request.id]
    moved += [f"- {i['title']}: misses its fixed date {_day(i['due'])}, ships {_day(i['ship'])}."
              f"{_tell(by_id[i['id']])}" for i in fixed]
    moved += [f"- {by_id[i].title}: paused, no date.{_tell(by_id[i])}" for i in sc.order if i in newly_paused]
    lines += ["", "Promised dates that move:", *(moved or ["- None."])]
    if fixed:
        lines += ["", f"The missed fixed date is accepted by {accepted_by}."]
    before = run(plan, Scenario.of(plan))["summary"]
    cost, hours = result["summary"]["cost"] - before["cost"], (
        result["summary"]["coaching_hours"] - before["coaching_hours"])
    lines += ["", f"What it costs: ${abs(cost):,} {'less ' if cost < 0 else ''}for partners and {hours} h of the team's time for coaching."]
    watch = risks(new, run(new, Scenario.of(new)))
    lines += ["", "What to watch:", *([f"- {r}" for r in watch] or ["- No fixed date is tight."])]
    changed = [i for i in items if i.id in redated or (request and i.id == request.id)]
    return {"plan": new.model_dump(mode="json"), "note": "\n".join(lines), "csv": changes_csv(changed),
            "changed": len(changed)}
