"""Puts the pieces together for the page: causes, the advised plan, the reader's plan and the question of AI review."""
from dataclasses import replace

from .notes import by_rule, rule_reading
from .plan import evaluate, plan_report
from .records import CAUSES, Change, RecordError, by_area, read_changes
from .replay import CATCHES, OPTIONS, Rules, replay


def place(changes: list[Change], chosen: dict[str, str]) -> tuple[list[Change], dict[str, str]]:
    """Fills in causes: the reader's choice first, then the file, then the rules."""
    known = {c.id for c in changes if c.defect != "none"}
    for cid, cause in chosen.items():
        if cid not in known:
            raise RecordError(f"There is no defect on change {cid[:40]}")
        if cause and cause not in CAUSES:
            raise RecordError(f"There is no cause {cause[:30]}")
    out, source = [], {}
    for c in changes:
        if c.defect != "none":
            cause, source[c.id] = (chosen[c.id], "you") if c.id in chosen else (c.cause, "file") if c.cause else (by_rule(c.note), "rules")
            c = replace(c, cause=cause)
        out.append(c)
    return out, source


def ai_review_question(areas: dict[str, list[Change]], rules: Rules, plan: dict[str, list[str]]) -> list[dict]:
    """What people found in low-risk changes, and what of it would reach customers if only an AI reviewed them under this plan."""
    rows = []
    for area, changes in areas.items():
        found = [c for c in changes if c.risk == "low" and c.found_by == "review"]
        bought = set(plan.get(area, ()))
        without, with_ai = replay(changes, bought - {"ai_review"}, rules), replay(changes, bought | {"ai_review"}, rules)
        major, minor = with_ai.major - without.major, with_ai.minor - without.minor
        rows.append({"area": area, "low_risk": sum(c.risk == "low" for c in changes), "changes": len(changes),
                     "found_major": sum(c.defect == "major" for c in found), "found_minor": sum(c.defect == "minor" for c in found),
                     "slip_major": major, "slip_minor": minor, "hours": without.hours - with_ai.hours, "answer": "no" if major > 1e-9 else "yes"})
    return rows


def effects(areas: dict[str, list[Change]], rules: Rules, plan: dict[str, list[str]]) -> dict[str, dict[str, dict]]:
    """What each single investment adds to the rest of the plan. Negative numbers are hours or defects less."""
    out: dict = {}
    for area, changes in areas.items():
        rest = set(plan.get(area, ()))
        for o in OPTIONS:
            a, b = replay(changes, rest - {o}, rules), replay(changes, rest | {o}, rules)
            out.setdefault(area, {})[o] = {"hours": round(b.hours - a.hours, 1), "major": round(b.major - a.major, 2), "minor": round(b.minor - a.minor, 2)}
    return out


def authors(areas: dict[str, list[Change]]) -> list[dict]:
    out = []
    for area, changes in areas.items():
        row = {"area": area}
        for who in ("ai", "person"):
            mine = [c for c in changes if c.author == who]
            row[who] = {"changes": len(mine), "escaped": sum(c.found_by == "customer" for c in mine),
                        "major": sum(c.found_by == "customer" and c.defect == "major" for c in mine)}
        out.append(row)
    return out


def answer(csv_text: str, chosen: dict[str, str], budget: int, catch: int, costs: dict[str, int], limits: dict[str, float],
           mine: dict[str, list[str]] | None) -> dict:
    given = read_changes(csv_text)
    # Notes that neither the file nor the rules place. They stay on top once they have a cause, so no row jumps away.
    unclear = {c.id for c in given if c.defect != "none" and not (c.cause or by_rule(c.note))}
    changes, source = place(given, chosen)
    areas = by_area(changes)
    limits = {a: limits.get(a, 1) for a in areas}
    rules = Rules(catch=catch / 100)
    advised = plan_report(areas, costs, budget, limits, rules)
    own = None
    if mine is not None:
        for area, options in mine.items():
            if area not in areas or any(o not in OPTIONS for o in options):
                raise RecordError("Your plan names an area or an investment that does not exist")
        own = evaluate(areas, mine, costs, limits, rules)
    covered = set().union(*CATCHES.values())
    defects = [{"id": c.id, "area": c.area, "defect": c.defect, "found_by": c.found_by, "author": c.author, "risk": c.risk, "repair": c.repair, "note": c.note,
                "cause": c.cause, "source": source[c.id],
                "why": "" if c.cause else rule_reading({"id": c.id, "note": c.note})["why"], "testable": c.cause in covered, "line": c.line} for c in changes if c.defect != "none"]
    defects.sort(key=lambda d: (d["found_by"] != "customer", d["id"] not in unclear, d["defect"] != "major", -d["repair"]))
    shown = mine if mine is not None else advised["plan"]
    return {"advised": advised, "mine": own, "defects": defects, "ai_review": ai_review_question(areas, rules, shown), "effects": effects(areas, rules, shown),
            "authors": authors(areas), "changes": len(changes), "budget": budget, "catch": catch, "costs": costs, "limits": limits}
