"""Grades one written answer against the brief."""
from .model import Scenario, fmt
from .reading import Item, Reading, read
from .rules import BROKEN, Plan, Slot, check, last_safe_moment
from .solver import Correction, best_plans, correct
from .writing import writing_checks


def plan_of(r: Reading) -> Plan:
    return {i.change: Slot(i.start, i.owner) for i in r.items if i.start is not None and not i.deferred}


def _facts(sc: Scenario, r: Reading, plan: Plan) -> list[dict]:
    out = []

    def add(about: str, item: Item | None, text: str, line: int | None = None) -> None:
        out.append({"kind": "fact", "rule": None, "about": about, "change": item.change if item else None,
                    "text": text, "line": item.line if item else line})

    for i in r.items:
        if i.deferred:
            continue
        c = sc.by_id[i.change]
        if i.backout is not None and i.backout != c.backout:
            add("backout", i, f"It says backing out takes {i.backout} minutes. The brief says {c.backout}.")
        if i.minutes is not None and i.minutes != c.minutes:
            add("minutes", i, f"It says the work takes {i.minutes} minutes. The brief says {c.minutes}.")
        if i.start is None:
            continue
        if i.end is not None and i.end != i.start + c.minutes:
            add("end", i, f"It says the work ends {fmt(sc, i.end)}. "
                          f"{c.minutes} minutes from {fmt(sc, i.start)} is {fmt(sc, i.start + c.minutes)}.")
        safe = last_safe_moment(sc, c, Slot(i.start, i.owner))
        if i.go_no_go is not None and i.go_no_go > safe:
            add("go_no_go", i, f"It leaves the go/no-go decision until {fmt(sc, i.go_no_go)}. "
                               f"Backing out takes {c.backout} minutes, so {fmt(sc, safe)} is the last safe moment.")
    for cid, line in r.unknown:
        out.append({"kind": "fact", "rule": None, "about": "invented", "change": cid,
                    "text": f"{cid} is not in the brief.", "line": line})
    if r.finish and plan:
        end = max(s.start + sc.by_id[i].minutes for i, s in plan.items())
        if r.finish[0] != end:
            add("finish", None, f"It says the work finishes at {fmt(sc, r.finish[0])}. "
                                f"Its own steps finish at {fmt(sc, end)}.", r.finish[1])
    return out


def grade(sc: Scenario, answer: str, disputes: dict[str, str] | None = None, reading: Reading | None = None) -> dict:
    disputes = disputes or {}
    r = reading or read(sc, answer)
    plan = plan_of(r)
    best = best_plans(sc)
    findings = []
    # Named without a readable time is the reader's gap until shown otherwise, so it is not held against the plan.
    vague = {i for i in r.named if i not in plan and not ((x := r.get(i)) and x.deferred)}
    for b in check(sc, plan):
        if b.rule == "required" and b.change in vague:
            continue
        if b.rule == "order" and vague & set(sc.by_id[b.change].after):
            continue
        item = r.get(b.change)
        findings.append({"kind": "rule", "rule": b.rule, "about": b.rule, "change": b.change, "text": b.text,
                         "line": item.line if item else None})
    findings += _facts(sc, r, plan)
    for c in sc.changes:
        item = r.get(c.id)
        if item is None or (item.start is None and not item.deferred):
            if c.id in vague:
                findings.append({"kind": "missing", "rule": None, "about": "time", "change": c.id,
                                 "text": f"The answer names {c.title}, but no start time could be read for it.",
                                 "line": item.line if item else r.named[c.id]})
            elif not c.must:
                findings.append({"kind": "missing", "rule": None, "about": "step", "change": c.id,
                                 "text": f"The answer says nothing about {c.title}, not even that it is left out.",
                                 "line": None})
        elif not item.deferred and item.owner is None:
            findings.append({"kind": "missing", "rule": None, "about": "owner", "change": c.id,
                             "text": "No owner from the brief is named for it, so skills and shifts cannot be checked.",
                             "line": item.line})
    left = [c.id for c in sc.changes if c.id not in plan]
    # Work that a better plan of the same shape would also have done
    enough = [d for d in best.deferred if set(d) <= set(left)]
    if best.plans and enough and not any(b["kind"] == "rule" for b in findings):
        for cid in [i for i in left if not any(i in d for d in enough)]:
            if not any(f["change"] == cid for f in findings):
                findings.append({"kind": "scope", "rule": None, "about": "scope", "change": cid,
                                 "text": f"{sc.by_id[cid].title} is left out, but a valid plan has room for it.",
                                 "line": r.get(cid).line if r.get(cid) else None})
    # breaches first, in the order of the rules, so the one with no way back is read before the rest
    order = list(BROKEN)
    findings.sort(key=lambda f: order.index(f["rule"]) if f["rule"] else len(order))
    for f in findings:
        f["title"] = BROKEN[f["rule"]] if f["kind"] == "rule" else None
        f["key"] = f"{f['kind']}:{f['about']}:{f['change'] or ''}"
        f["disputed"] = disputes.get(f["key"], "").strip()[:300]
    live = [f for f in findings if not f["disputed"]]
    broken = [f for f in live if f["kind"] == "rule"]
    writing = writing_checks(sc, r, answer)
    good = sum(w["ok"] for w in writing)

    solvable = bool(best.plans) or not best.proven
    if not solvable:
        verdict, headline = "Brief broken", "No plan can satisfy this brief, so no answer to it can be graded fairly."
    elif not plan and not vague:
        verdict, headline = "Reject", "There is no plan in this answer: no change has a start time."
    elif broken:
        n = len(broken)
        verdict = "Reject"
        headline = (f"{'It reads well, but the' if good == len(writing) else 'The'} plan breaks "
                    f"{n} rule{'s' if n > 1 else ''} of the brief.")
    elif any(f["about"] == "time" for f in live):
        n = sum(f["about"] == "time" for f in live)
        verdict = "Unclear"
        headline = f"No start time could be read for {n} change{'s' if n > 1 else ''}, so it is too soon to judge."
    elif live:
        n = len(live)
        verdict, headline = "Revise", f"The plan would work. {n} point{'s' if n > 1 else ''} to put right first."
    elif aside := len(findings) - len(live):
        verdict = "Accept"
        headline = f"Nothing is left against it after you set {aside} finding{'s' if aside > 1 else ''} aside."
    else:
        verdict = "Accept"
        headline = ("The plan holds and it is written up in full." if good == len(writing) else
                    "The plan holds. The write-up is thin, but nothing in it is wrong.")

    steps = []
    for c in sc.changes:
        i, s = r.get(c.id), plan.get(c.id)
        steps.append({"change": c.id, "title": c.title, "deferred": bool(i and i.deferred), "read": i is not None,
                      "owner": i.owner if i else None, "line": i.line if i else None,
                      "by_model": bool(i and i.by_model), "backout": c.backout, "minutes": c.minutes,
                      "start": s.start if s else None, "start_text": fmt(sc, s.start) if s else None,
                      "end_text": fmt(sc, s.start + c.minutes) if s else None,
                      "back_text": fmt(sc, s.start + c.minutes + c.backout) if s else None})

    def fixed() -> Plan | None:
        return correct(sc, plan).plan

    return {"verdict": verdict, "headline": headline, "solvable": solvable, "proven": best.proven,
            "findings": findings, "writing": writing, "steps": steps, "lines": r.lines, "_plan_fixed": fixed}


def correction(sc: Scenario, answer: str, reading: Reading | None = None) -> tuple[Correction, Plan]:
    given = plan_of(reading or read(sc, answer))
    return correct(sc, given), given
