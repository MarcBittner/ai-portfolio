"""One answer for one week: the plan, what stands behind it, and the update for the head of the team."""
from dataclasses import replace
from datetime import date

from .plan import Overloaded, make_plan, missing_hours, usual_ways
from .rates import evidence, needed_catches
from .tables import Desk


def said(d: date) -> str:
    return f"{d:%A} {d.day} {d:%B} {d.year}"


def count(n: float, one: str, many: str = "") -> str:
    return f"{n:g} {one if n == 1 else many or one + 's'}"


def listed(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else "none"


def answer(desk: Desk, today: date, version: str, limit: float, hours: dict[str, float], stand_in: bool = False) -> dict:
    people = [replace(p, hours=hours.get(p.name, p.hours)) for p in desk.people]
    e = evidence(desk.reviews, desk.tests, [a.name for a in desk.areas], version, today)
    plan = make_plan(desk.changes, desk.areas, people, e, limit)
    try:
        (missing, fewest), searched = missing_hours(desk.changes, desk.areas, people, e, limit), True
    except Overloaded:
        missing, fewest, searched = None, False, False
    everything, trust = usual_ways(desk.changes, desk.areas, people, e)
    waits = [d for d in plan.decisions if d.kind == "wait"]
    held = list(dict.fromkeys(d.change.target or "the release" for d in waits if d.change.release))
    if held and missing == {}:  # the plan ran out of time, though the hours would do
        missing, searched = None, False
    out = {
        "decisions": [{"id": d.change.id, "title": d.change.title, "area": d.change.area, "author": d.change.author, "agent": d.change.agent,
                       "minutes": d.change.minutes, "release": d.change.target, "blocks": d.change.release, "kind": d.kind,
                       "person": d.person, "why": d.why} for d in plan.decisions],
        "areas": [{"name": a.name, "repair_days": a.repair_days, "always": a.always,
                   "stories": e.stories[a.name], "defects": e.defects[a.name], "caught": e.caught[a.name], "missed": e.missed[a.name],
                   "tested": e.tested[a.name], "defect_rate": e.defect_rate(a.name), "miss_rate": e.miss_rate(a.name),
                   "hidden": e.hidden(a.name), "days": e.hidden(a.name) * a.repair_days,
                   "word": not a.always and e.hidden(a.name) * a.repair_days <= limit,
                   "needed": None if a.always else needed_catches(e, a.name, a.repair_days, limit)} for a in desk.areas],
        "people": [{"name": p.name, "areas": p.areas, "hours": p.hours,
                    "used": sum(d.change.minutes for d in plan.decisions if d.person == p.name) / 60} for p in people],
        "ways": {"everything": everything, "trust": trust,
                 "plan": {"out": len(plan.decisions) - len(waits), "wait": len(waits), "repair_days": plan.repair_days}},
        "need_hours": sum(c.minutes for c in desk.changes) / 60, "have_hours": sum(p.hours for p in people),
        "catch": {"full": [e.full_caught, e.full_caught + e.full_missed], "quick": [e.quick_caught, e.quick_caught + e.quick_missed]},
        "pace": {"full": e.full_pace, "quick": e.quick_pace}, "young": e.young,
        "held": held, "missing": missing, "fewest": fewest, "searched": searched, "exact": plan.exact,
        "versions": list(dict.fromkeys([r.version for r in desk.reviews] + [t.version for t in desk.tests])),
    }
    return {**out, "update": update(out, today, version, limit, stand_in)}


def update(o: dict, today: date, version: str, limit: float, stand_in: bool) -> str:
    kinds = {k: [d for d in o["decisions"] if d["kind"] == k] for k in ("person", "agent", "wait")}
    stuck = [d for d in kinds["wait"] if d["blocks"]]
    named = listed([f"{d['id']} ({d['title']})" for d in stuck])
    lines = [f"Review call, {said(today)}", ""]
    if not stuck:
        lines.append("No decision needed. Each change that blocks a release gets through this week.")
    elif o["missing"]:
        ask = listed([f"{count(h, 'more hour')} from {n}" for n, h in o["missing"].items()])
        lines.append(f"Decision needed: {ask} for reviews this week. Without it {listed(o['held'])} does not get {named}.")
    elif not o["searched"]:
        lines.append(f"Decision needed: {listed(o['held'])} does not get {named}. The search for the missing hours took too long.")
    else:
        lines.append(f"Decision needed: {listed(o['held'])} does not get {named}. More hours cannot fix this: "
                     "nobody else knows the area, or more than 8 extra hours a person would be needed. Move the change or train a second reviewer.")
    total = len(o["decisions"])
    lines += ["", f"This week: {count(total, 'change')} for approval. A person reviews {len(kinds['person'])}, "
                  f"{len(kinds['agent'])} go out on the review agent's word, {len(kinds['wait'])} wait."]
    ways = o["ways"]
    lines.append(f"Expected repair from what goes out: {ways['plan']['repair_days']:.1f} days. Reviewing everything at the pace the hours allow: "
                 f"{ways['everything']['repair_days']:.1f}. Trusting the agent throughout: {ways['trust']['repair_days']:.1f}.")
    enough = [a["name"] for a in o["areas"] if a["word"]]
    caught = sum(a["caught"] for a in o["areas"])
    seen = caught + sum(a["missed"] for a in o["areas"])
    lines += ["", f"Review agent, version {version}: " + (f"it caught {caught} of {seen} known defects." if seen else "it has no record yet.")]
    if stand_in:
        lines[-1] += " The desk's fixed rules stood in for the agent in its known-bug test."
    lines.append(f"Its word is enough for {listed(enough)}. " if enough else "Its word is not enough in any area. ")
    lines[-1] += f"The limit is {limit:g} days of expected repair for one change."
    alone = [d for d in kinds["wait"] if "their own change" in d["why"] or "Nobody on the list" in d["why"]]
    if alone:
        lines += ["", f"Second reviewer missing: {listed([d['id'] + ' (' + d['area'] + ')' for d in alone])}."]
    return "\n".join(lines) + "\n"
