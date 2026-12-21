"""Release scope -> ranked test plan with coverage gaps, explicit tradeoffs and clarification questions."""

from __future__ import annotations

from . import criteria, design, llm, parser

IMPACT = {"high": 5, "medium": 3, "low": 1}
RISK = {"high": 5, "medium": 3, "low": 1}
SCOPE = {"new": 3, "change": 2, "fix": 1}
DEFAULT_BUDGET = 8.0


def score(story: parser.Story) -> int:
    return IMPACT[story.impact] * 4 + RISK[story.risk] * 4 + SCOPE[story.scope] * 2


def hours_needed(story: parser.Story, check: criteria.StoryCheck) -> float:
    h = 1.0 + 0.5 * max(0, len(story.criteria) - 1)
    if story.risk == "high":
        h += 0.5
    if check.state in ("vague", "missing"):
        h += 0.5
    elif check.state == "partial":
        h += 0.25
    return round(h, 2)


def _clean_num(x: float) -> int | float:
    return int(x) if float(x).is_integer() else round(x, 2)


def build_plan(text: str, budget_hours: float | None = None) -> dict:
    rel = parser.parse_scope(text)
    if budget_hours is not None:
        if budget_hours < 0 or budget_hours > 80:
            raise parser.ScopeError("budget hours must be between 0 and 80")
        budget = float(budget_hours)
    else:
        budget = float(rel.budget_hours) if rel.budget_hours is not None else DEFAULT_BUDGET
    records = []
    for index, story in enumerate(rel.stories):
        check = criteria.analyze_story(story)
        cases: list[dict] = []
        for i, c in enumerate(check.criteria, 1):
            cases.extend(design.cases_for_criterion(story.sid, i, c))
        for gap in check.gaps:
            if gap != "happy path":
                cases.append({"kind": "gap", "criterion": None,
                              "text": f"Open gap: no acceptance criterion covers {gap}; see the clarification question"})
        records.append({
            "sid": story.sid,
            "index": index,
            "title": story.title,
            "impact": story.impact,
            "risk": story.risk,
            "scope": story.scope,
            "score": score(story),
            "criteria_count": len(story.criteria),
            "criteria_state": check.state,
            "criteria": [c.as_dict() for c in check.criteria],
            "expected": check.expected,
            "gaps": check.gaps,
            "hours_needed": hours_needed(story, check),
            "test_cases": cases,
            "questions": design.questions_for_story(story.title, check),
        })
    ranked = sorted(records, key=lambda r: (-r["score"], -IMPACT[r["impact"]], -RISK[r["risk"]], -SCOPE[r["scope"]], r["index"]))
    remaining = budget
    covered: list[str] = []
    deferred: list[str] = []
    for rank, rec in enumerate(ranked, 1):
        rec["rank"] = rank
        if rec["hours_needed"] <= remaining + 1e-9:
            rec["decision"] = "cover"
            rec["hours"] = rec["hours_needed"]
            remaining -= rec["hours_needed"]
            rec["shortfall_hours"] = 0.0
            covered.append(rec["sid"])
        else:
            rec["decision"] = "defer"
            rec["hours"] = 0.0
            rec["shortfall_hours"] = round(rec["hours_needed"] - remaining, 2)
            rec["left_when_deferred"] = round(max(0.0, remaining), 2)
            deferred.append(rec["sid"])
    remaining = round(max(0.0, remaining), 2)
    by_sid = {r["sid"]: r for r in ranked}
    tradeoffs: list[str] = []
    for sid in deferred:
        r = by_sid[sid]
        gaps = ", ".join(r["gaps"]) if r["gaps"] else "none"
        tradeoffs.append(
            f"{sid} ({r['title']}) deferred: needs {_clean_num(r['hours_needed'])} h, {_clean_num(r['left_when_deferred'])} h left "
            f"(short by {_clean_num(r['shortfall_hours'])} h); untested if released: {r['criteria_count']} criteria, "
            f"open gaps: {gaps}; impact {r['impact']}, risk {r['risk']}."
        )
    if deferred and covered:
        min_covered_rank = min(by_sid[s]["rank"] for s in covered)
        skipped = [s for s in deferred if by_sid[s]["rank"] < min_covered_rank or
                   any(by_sid[c]["rank"] > by_sid[s]["rank"] for c in covered)]
        for sid in skipped:
            r = by_sid[sid]
            lower = [c for c in covered if by_sid[c]["rank"] > r["rank"]]
            if lower:
                tradeoffs.append(
                    f"Packing tradeoff: {sid} (rank {r['rank']}) needs {_clean_num(r['hours_needed'])} h and did not fit in the "
                    f"time left, while lower-ranked {', '.join(lower)} fitted the leftover hours."
                )
    gap_stories = [r for r in ranked if r["gaps"]]
    coverage_gaps = []
    for r in ranked:
        for gap in r["gaps"]:
            coverage_gaps.append({"sid": r["sid"], "title": r["title"], "gap": gap, "criteria_state": r["criteria_state"],
                                  "statement": f"{r['title']}: no acceptance criterion covers {gap}"})
    questions = [q for r in ranked for q in r["questions"]]
    total_needed = round(sum(r["hours_needed"] for r in ranked), 2)
    extra_hours = round(max(0.0, total_needed - budget), 2)
    facts = {
        "budget": _clean_num(budget),
        "total": len(ranked),
        "covered": len(covered),
        "deferred": deferred,
        "gap_stories": len(gap_stories),
        "questions": len(questions),
    }
    return {
        "release": rel.name,
        "budget_hours": _clean_num(budget),
        "hours_needed_total": total_needed,
        "extra_hours_for_full_coverage": extra_hours,
        "remaining_hours": _clean_num(remaining),
        "stories": ranked,
        "rank_order": [r["sid"] for r in ranked],
        "covered": covered,
        "deferred": deferred,
        "tradeoffs": tradeoffs,
        "coverage_gaps": coverage_gaps,
        "totals": {
            "stories": len(ranked),
            "covered_stories": len(covered),
            "deferred_stories": len(deferred),
            "criteria": sum(r["criteria_count"] for r in ranked),
            "measurable_criteria": sum(1 for r in ranked for c in r["criteria"] if c["measurable"]),
            "vague_criteria": sum(1 for r in ranked for c in r["criteria"] if not c["measurable"]),
            "missing_criteria_stories": sum(1 for r in ranked if r["criteria_state"] == "missing"),
            "gap_stories": len(gap_stories),
            "gaps": len(coverage_gaps),
            "questions": len(questions),
        },
        "facts": facts,
        "summary_template": llm.template(facts),
    }


def clarify(text: str, budget_hours: float | None = None, visitor: str = "") -> dict:
    plan = build_plan(text, budget_hours)
    existing = [q["question"] for r in plan["stories"] for q in r["questions"]]
    accepted, rejected, reply = llm.propose_questions(text, existing, visitor)
    low_stories = [(r["sid"], (r["title"] + " " + " ".join(c["text"] for c in r["criteria"])).lower()) for r in plan["stories"]]
    for q in accepted:
        quote = q["quote"].lower()
        q["sid"] = next((sid for sid, body in low_stories if quote in body), None)
    summary = llm.narrate(plan["facts"], visitor)
    return {
        "extra_questions": accepted,
        "rejected_questions": rejected,
        "model": {"tier": reply.tier, "label": reply.label, "ran": reply.ok},
        "summary": {"text": summary.text, "tier": summary.tier, "label": summary.label, "grounded": summary.ok},
        "plan": plan,
    }
