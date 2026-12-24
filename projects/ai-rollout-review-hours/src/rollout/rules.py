"""The call every two weeks for each team: widen, hold or narrow AI-assisted coding."""
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from math import ceil

from .compare import FAILURE_WINDOW_DAYS, Comparison, compare
from .hours import Areas, Cover, Loan, LoanError, Need, check_loans, cover, suggest
from .intake import Change, Reviewer

SCOPES = ("Paused", "Pilot group", "Half the team", "Whole team")
DEFAULT_SCOPE = 2
RECENT_DAYS = 28
# Below this many changed lines a fast review says nothing.
SKIM_MIN_LINES = 50
# With less than this share of today's code readable, holding is not a safe choice either.
READABLE_SHARE = 0.75


@dataclass(frozen=True)
class Rules:
    margin: float = 5.0
    min_changes: int = 30
    pace: int = 400
    skim_limit: float = 20.0
    growth: float = 25.0


@dataclass
class Team:
    name: str
    scope: int
    rows: list[Change]
    recent: list[Change]
    weeks: float
    comparison: Comparison
    skimmed_pct: float
    unreviewed_high_risk: list[str]
    needs: dict[str, Areas]


def h(value: float) -> str:
    return f"{value:g} h"


def _half_hours(lines_per_week: float, factor: float, pace: int) -> float:
    return ceil(lines_per_week * factor / pace * 2 - 1e-9) / 2


def skimmed(c: Change, pace: int) -> bool:
    return c.lines > SKIM_MIN_LINES and c.review_minutes < c.lines / (2 * pace) * 60


def _independent(c: Change) -> bool:
    return bool(c.reviewer) and c.reviewer.lower() != c.author.lower()


def measure(rows: list[Change], scopes: dict[str, int], rules: Rules, as_of: date) -> list[Team]:
    rows = [r for r in rows if r.merged < as_of]
    if not rows:
        return []
    first = min(r.merged for r in rows)
    days = max(7, min(RECENT_DAYS, (as_of - first).days))
    teams = []
    grouped = defaultdict(list)
    for r in rows:
        grouped[r.team].append(r)
    for name, mine in grouped.items():
        recent = [r for r in mine if r.merged >= as_of - timedelta(days=days)]
        lines: dict[str, int] = defaultdict(int)
        for r in recent:
            lines[r.area] += r.lines
        needs = {action: {(name, a): _half_hours(n * 7 / days, factor, rules.pace) for a, n in sorted(lines.items())}
                 for action, factor in (("narrow", 1 / (1 + rules.growth / 100)), ("hold", 1),
                                        ("widen", 1 + rules.growth / 100))}
        ai = [r for r in mine if r.ai]
        teams.append(Team(
            name, scopes.get(name, DEFAULT_SCOPE), mine, recent, days / 7, compare(mine, as_of),
            round(100 * sum(skimmed(r, rules.pace) for r in ai) / len(ai), 1) if ai else 0.0,
            [r.id for r in ai if r.risk == "high" and not _independent(r)], needs))
    return teams


def _points(value: float) -> str:
    return f"{value:+.1f} points"


def judge(t: Team, people: list[Reviewer], loans: list[Loan], rules: Rules) -> dict:
    c = t.comparison
    covers = {a: cover(t.name, t.needs[a], people, loans) for a in ("narrow", "hold", "widen")}
    now, after = covers["hold"], covers["widen"]
    enough = min(c.ai_matched, c.hand_matched) >= rules.min_changes
    worse = enough and c.low > 0
    proven = enough and c.high < rules.margin
    readable = now.covered >= READABLE_SHARE * now.need
    honest = t.skimmed_pct <= rules.skim_limit and not t.unreviewed_high_risk

    if not enough:
        quality = "Not judged: too few comparable changes"
    else:
        span = f"{_points(c.gap)} (between {c.low:+.1f} and {c.high:+.1f})"
        quality = (f"AI-assisted changes fail more often, beyond chance: {span}" if worse
                   else f"Worst likely gap is under the {rules.margin:g} point margin: {span}" if proven
                   else f"Not settled. The gap could be as bad as {c.high:+.1f} points; the margin is {rules.margin:g}")
    review = f"{t.skimmed_pct:g}% of AI-assisted changes were skimmed; the limit is {rules.skim_limit:g}%"
    if t.unreviewed_high_risk:
        review += (f". High-risk AI-assisted changes without an independent reviewer: {len(t.unreviewed_high_risk)}")

    def hours_text(x: Cover) -> str:
        where = ", ".join(f"{a} {h(g)}" for a, g in x.gaps.items())
        return f"{h(x.covered)} of {h(x.need)} a week covered" + (f". Short in {where}" if where else "")

    gates = [
        {"key": "evidence", "name": "Enough to compare", "ok": enough,
         "text": f"{c.ai_matched} AI-assisted and {c.hand_matched} hand-written changes of the same risk and size; "
                 f"{rules.min_changes} of each needed"},
        {"key": "quality", "name": "Fails no more than hand-written", "ok": proven and not worse, "text": quality},
        {"key": "review", "name": "Reviews were real", "ok": honest, "text": review},
        {"key": "hours_now", "name": "Today's code can be reviewed", "ok": readable,
         "text": f"{hours_text(now)}. At least {READABLE_SHARE:.0%} must be covered"},
        {"key": "hours_after", "name": "The extra code can be reviewed too", "ok": after.short == 0, "text": hours_text(after)},
    ]
    failed = [g["key"] for g in gates if not g["ok"]]
    lowest = t.scope == 0
    if (worse or not readable) and not lowest:
        advice = "narrow"
        why = ("Fails more often than hand-written, beyond chance" if worse
               else "More code is arriving than the team can review")
    elif lowest and (worse or not readable):
        advice, why = "hold", "Already paused, and the reason still stands"
    elif failed:
        advice = "hold"
        why = {"evidence": "Too few comparable changes to judge",
               "quality": "The failure gap is not settled yet",
               "review": "Reviews are being skimmed or skipped",
               "hours_after": "Quality passes, but nobody to review the extra code"}[failed[0]]
    elif t.scope == len(SCOPES) - 1:
        advice, why = "hold", "All checks pass, and the whole team already has it"
    else:
        advice, why = "widen", "All checks pass"

    ai_now = sum(r.ai for r in t.recent) * 2 / t.weeks
    all_now = len(t.recent) * 2 / t.weeks
    growth = rules.growth / 100
    ai_changes = {"hold": ai_now, "widen": ai_now + all_now * growth,
                  "narrow": max(0.0, ai_now - all_now * (1 - 1 / (1 + growth)))}
    options = {}
    for action, x in covers.items():
        step = {"narrow": -1, "hold": 0, "widen": 1}[action]
        if not 0 <= t.scope + step < len(SCOPES):
            continue
        options[action] = {
            "to": SCOPES[t.scope + step], "need": x.need, "covered": x.covered, "short": x.short,
            "extra_failures": round(c.gap / 100 * ai_changes[action], 1) + 0.0 if enough else None}
    return {"advice": advice, "why": why, "gates": gates, "options": options, "covers": covers,
            "evidence_ok": not [k for k in failed if k != "hours_after"] and t.scope < len(SCOPES) - 1, "worse": worse}


def _load(teams: list[Team], people: list[Reviewer], loans: list[Loan], verdicts: dict[str, dict], pace: int) -> list[dict]:
    lent = check_loans(people, loans)
    today: dict[str, float] = defaultdict(float)
    for t in teams:
        for r in t.recent:
            if _independent(r):
                today[r.reviewer] += r.lines / pace / t.weeks
    planned: dict[str, float] = defaultdict(float)
    for v in verdicts.values():
        for readers in v["covers"][v["advice"]].plan.values():
            for who, hours in readers.items():
                planned[who] += hours
    out = []
    for p in people:
        mates = [q for q in people if q.team == p.team and q.name != p.name]
        used = {r.area for t in teams if t.name == p.team for r in t.recent}
        out.append({
            "name": p.name, "team": p.team, "hours": p.hours, "areas": list(p.areas), "lent": lent.get(p.name, 0),
            "today": round(today[p.name], 1), "planned": planned[p.name],
            "load_pct": round(100 * today[p.name] / p.hours) if p.hours else None,
            "only_reader_of": [a for a in p.areas if a in used and not any(a in q.areas for q in mates)]})
    return sorted(out, key=lambda x: (-(x["load_pct"] or 0), x["name"]))


def review(rows: list[Change], people: list[Reviewer], scopes: dict[str, int], rules: Rules, loans: list[Loan],
           as_of: date) -> dict:
    check_loans(people, loans)
    teams = measure(rows, scopes, rules, as_of)
    areas = {k for t in teams for k in t.needs["hold"]}
    for loan in loans:
        if (loan.team, loan.area) not in areas:
            raise LoanError(f"{loan.team} has no recent code in {loan.area}")
    verdicts = {t.name: judge(t, people, loans, rules) for t in teams}
    before = {t.name: judge(t, people, [], rules)["advice"] for t in teams} if loans else {}
    out = []
    for t in teams:
        v = verdicts[t.name]
        advice = v["advice"]
        hold, chosen = v["covers"]["hold"], v["covers"][advice]
        out.append({
            "team": t.name, "scope": t.scope, "from": SCOPES[t.scope], "to": v["options"][advice]["to"],
            "advice": advice, "why": v["why"], "advice_before_loans": before.get(t.name, advice),
            "gates": v["gates"], "options": v["options"], "compare": asdict(t.comparison),
            "skimmed_pct": t.skimmed_pct, "unreviewed_high_risk": t.unreviewed_high_risk,
            "changes_per_week": round(len(t.recent) / t.weeks, 1),
            "areas": [{"area": a, "today": hold.need and t.needs["hold"][(n, a)], "need": need,
                       "short": chosen.gaps.get(a, 0), "after_widening": t.needs["widen"][(n, a)],
                       "short_after_widening": v["covers"]["widen"].gaps.get(a, 0),
                       "readers": [{"name": w, "hours": x} for w, x in sorted(chosen.plan.get((n, a), {}).items())]}
                      for (n, a), need in t.needs[advice].items()]})
    known = {p.name for p in people}
    used = [r for r in rows if r.merged < as_of]
    warnings = []
    if len(used) < len(rows):
        warnings.append(f"{len(rows) - len(used)} changes merged on or after {as_of} are ignored")
    strangers = {r.reviewer for r in used if _independent(r) and r.reviewer not in known}
    if strangers:
        warnings.append(f"{len(strangers)} people who reviewed changes are not in the reviewer list, "
                        "so their hours count as zero")
    assumed = [t.name for t in teams if t.name not in scopes]
    if assumed:
        warnings.append(f"Present use of AI-assisted coding is not known for {', '.join(assumed)}; it is taken as "
                        f"{SCOPES[DEFAULT_SCOPE].lower()}. Set it in each team's panel")
    return {"as_of": as_of.isoformat(), "scopes": SCOPES, "rules": asdict(rules), "teams": out,
            "loans": [asdict(x) for x in loans], "warnings": warnings, "org": _org(used, out, as_of),
            "reviewers": _load(teams, people, loans, verdicts, rules.pace), "failure_window": FAILURE_WINDOW_DAYS}


def _org(rows: list[Change], teams: list[dict], as_of: date) -> dict:
    growth = None
    if rows:
        first = min(r.merged for r in rows)
        if (as_of - first).days >= 2 * RECENT_DAYS:
            early = sum(r.merged < first + timedelta(days=RECENT_DAYS) for r in rows)
            late = sum(r.merged >= as_of - timedelta(days=RECENT_DAYS) for r in rows)
            growth = round(100 * (late / early - 1))
    judged = [t["compare"] for t in teams if t["compare"]["raw_gap"] is not None]
    return {"growth_pct": growth, "changes": len(rows), "teams": len(teams),
            "ai_pct": round(100 * sum(r.ai for r in rows) / len(rows)) if rows else 0,
            "raw_safer": sum(c["raw_gap"] < 0 for c in judged),
            "worse": sum(t["compare"]["low"] is not None and t["gates"][0]["ok"] and t["compare"]["low"] > 0 for t in teams),
            "raw_safer_but_worse": [t["team"] for t in teams if t["gates"][0]["ok"] and t["compare"]["low"] > 0
                                    and t["compare"]["raw_gap"] < 0],
            "calls": {a: sum(t["advice"] == a for t in teams) for a in ("widen", "hold", "narrow")}}


def suggest_loans(rows: list[Change], people: list[Reviewer], scopes: dict[str, int], rules: Rules, as_of: date) -> list[Loan]:
    needs = []
    for t in measure(rows, scopes, rules, as_of):
        v = judge(t, people, [], rules)
        # Hours can lift a team out of "nobody can read it", never out of a proven quality gap.
        base = "narrow" if v["worse"] and t.scope > 0 else "hold"
        can_widen = not [g for g in v["gates"] if not g["ok"] and not g["key"].startswith("hours")] and t.scope < 3
        needs.append(Need(t.name, t.needs[base], t.needs["widen"] if can_widen else None))
    return suggest(needs, people)
