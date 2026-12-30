"""Every figure and every step up is computed here from the reviewer's calls; nothing is stored."""

from .content import CASES, CUSTOMERS, TASKS

NEEDED = 6
ALLOWED_FIXES = 2
LEVELS = ["Drafts only", "Acts, a person checks a sample"]


def rank(written: dict[str, bool] | None = None) -> list[dict]:
    rows = []
    for key, (name, volume, minutes, cost, has_rule) in TASKS.items():
        has_rule = (written or {}).get(key, has_rule)
        hours = round(volume * minutes / 60)
        if not has_rule:
            verdict, why = "write the rule first", "Nobody can say what a right answer is."
        elif cost == "high":
            verdict, why = "drafts only", "A mistake reaches a resident's money or legal standing."
        else:
            verdict, why = "good first task", f"Written rule, {cost} cost of a mistake, about {hours} hours a month."
        rows.append({"key": key, "name": name, "hours": hours, "volume": volume, "cost": cost,
                     "rule": has_rule, "verdict": verdict, "why": why})
    order = {"good first task": 0, "drafts only": 1, "write the rule first": 2}
    return sorted(rows, key=lambda r: (order[r["verdict"]], -r["hours"]))


def trial(task: str, calls: list[bool], written: dict[str, bool] | None = None) -> dict:
    """calls[i] is True when the reviewer approved draft i, False when they corrected it."""
    row = next(r for r in rank(written) if r["key"] == task)
    drafts = CASES[task]["drafts"]
    if len(calls) > len(drafts):
        raise ValueError("more calls than drafts")
    right = [(approved, ok) for approved, (_, _, ok) in zip(calls, drafts, strict=False)]
    missed = [i for i, (approved, ok) in enumerate(right) if approved and not ok]
    fixes = sum(1 for approved, _ in right if not approved)
    level, blockers = 0, []
    if not row["rule"]:
        blockers.append("The rule for this task is not written down.")
    if row["cost"] == "high":
        blockers.append("Mistakes here cost too much: it stays at drafts, whatever the score.")
    if len(calls) < NEEDED:
        blockers.append(f"{NEEDED - len(calls)} more reviews needed.")
    if fixes > ALLOWED_FIXES:
        blockers.append(f"{fixes} drafts needed correcting; at most {ALLOWED_FIXES} are allowed.")
    if missed:
        blockers.append("A wrong draft was approved. Go through the rule with the team and restart the trial.")
    if not blockers:
        level = 1
    return {"reviewed": len(calls), "total": len(drafts), "fixes": fixes, "missed": missed,
            "level": level, "level_name": LEVELS[level], "blockers": blockers}


def portfolio() -> list[dict]:
    out = []
    for key, c in CUSTOMERS.items():
        first, last = c["weekly_use"][0], c["weekly_use"][-1]
        trained = round(100 * c["trained"] / c["staff"])
        if last < first or c["open_issues"] >= 3:
            flag, action = "at risk", "Visit this week: retrain the team and close the open issues."
        elif last >= 70 and trained >= 75 and c["open_issues"] == 0:
            flag, action = "ready to expand", "Propose the next task from the ranking."
        else:
            flag, action = "settling in", "Keep training until most of the team uses it."
        out.append({"key": key, **c, "use": last, "change": last - first, "trained_pct": trained,
                    "flag": flag, "action": action})
    return sorted(out, key=lambda r: ["at risk", "settling in", "ready to expand"].index(r["flag"]))


def note(customer: str, task: str, calls: list[bool], written: dict[str, bool] | None = None) -> str:
    c = next(r for r in portfolio() if r["key"] == customer)
    ranking = rank(written)
    row, t = next(r for r in ranking if r["key"] == task), trial(task, calls, written)
    nxt = next((r for r in ranking if r["verdict"] == "good first task" and r["key"] != task), None)
    lines = [
        f"Check-in: {c['name']} ({c['flag']})",
        f"Use: {c['use']}% of the team this week ({c['change']:+d} points in four weeks). "
        f"Trained: {c['trained']} of {c['staff']}. Open issues: {c['open_issues']}.",
        f"Trial, {row['name'].lower()}: {t['reviewed']} drafts reviewed, {t['fixes']} corrected, "
        f"{len(t['missed'])} wrong approved. Agent now: {t['level_name'].lower()}.",
        "Holding it back: " + " ".join(t["blockers"]) if t["blockers"] else
        "Next step: the agent acts, and one person checks a sample each week.",
        f"This account: {c['action']}",
    ]
    if nxt:
        lines.append(f"Candidate after this: {nxt['name'].lower()} (about {nxt['hours']} hours a month).")
    return "\n".join(lines)
