"""Which parts of the lookup are shared, which stay with a team, and what that costs in answers and hours."""

import math
import time
from dataclasses import asdict, dataclass

from .lookup import Index, is_right, look_up
from .tables import PARTS, SAME_VALUES, WEEKS, Change, Data, Team

MIN_QUESTIONS = 10
CLEAR = 0.10
MAX_WAIT = 1
MOVE_WEEKS = 2
TUNED_OFTEN = 5


def chance(fixed: int, broken: int) -> float:
    """One-sided sign test: how often a coin would give at least this many better answers among the changed ones."""
    n = fixed + broken
    return sum(math.comb(n, k) for k in range(fixed, n + 1)) / 2**n


def verdict(fixed: int, broken: int, must_failing: int, must_fixed: int, total: int) -> str:
    if must_failing:
        return "stop"
    if broken > fixed:
        return "worse"
    if must_fixed:
        return "first"
    if total < MIN_QUESTIONS:
        return "few"
    if not fixed and not broken:
        return "same"
    return "clear" if chance(fixed, broken) <= CLEAR else "unclear"


@dataclass(frozen=True)
class Replay:
    today_hours: float
    owner_hours: float
    team_hours: float
    requests: int
    longest_wait: int
    unfinished: int
    overloaded: bool
    repeats: int


def replay(changes: list[Change], shared: set[str], owner_hours: float, request_hours: float) -> Replay:
    """Last quarter again: a fault in a shared part is one request to the owner, first come first served."""
    first: dict[tuple[str, str], int] = {}
    team_hours = 0.0
    repeats = 0
    for c in sorted(changes, key=lambda c: c.week):
        if c.part not in shared:
            team_hours += c.hours
            continue
        key = (c.part, " ".join(c.fault.lower().split()))
        repeats += key in first
        first.setdefault(key, int(c.week))
    waits, unfinished, work_left, week = [], 0, 0.0, 0
    # The owner's hours are spent week by week; hours not used in a quiet week are gone.
    queue = sorted(first.values())
    done = 0
    for week in range(1, WEEKS + 1):
        budget = owner_hours
        while done < len(queue) and queue[done] <= week and budget > 0:
            work_left = work_left or request_hours
            spent = min(budget, work_left)
            budget -= spent
            work_left -= spent
            if work_left > 1e-9:
                break
            work_left = 0.0
            waits.append(week - queue[done])
            done += 1
    unfinished = len(queue) - done
    waits += [WEEKS - w for w in queue[done:]]
    longest = max(waits, default=0)
    return Replay(sum(c.hours for c in changes), len(queue) * request_hours, team_hours, len(queue), longest,
                  unfinished, longest > MAX_WAIT or unfinished * request_hours > owner_hours, repeats)


def weeks_to_move(week_hours: float, items: list[tuple[str, float, bool]], move_hours: float) -> dict:
    free = max(0, week_hours - sum(h for _, h, _ in items))
    gap = max(0, move_hours / MOVE_WEEKS - free)
    undated = sorted((h, name) for name, h, dated in items if not dated and h)
    enough = [x for x in undated if x[0] >= gap]
    pause = None if not gap or not undated else (enough[0] if enough else undated[-1])[1]
    return {"free": free, "weeks": math.ceil(move_hours / free) if free else (0 if not move_hours else None),
            "gap": gap, "pause": pause, "covers": not gap or bool(enough)}


class TooSlow(Exception):
    pass


def settings_for(team: Team, plan: dict) -> dict[str, str]:
    own = team.settings | plan["changes"].get(team.name, {})
    return {p: plan[p]["value"] if plan[p]["mode"] == "same" else own[p] for p in PARTS}


def answer(data: Data, team: Team, question, settings: dict[str, str]):
    key = (question.n, *(settings[p] for p in PARTS))
    if key not in team.memo:
        if data.deadline and time.monotonic() > data.deadline:
            raise TooSlow
        if settings["passage"] not in team.memo:
            team.memo[settings["passage"]] = Index(team.documents, settings["passage"])
        words = {"none": {}, "merged": data.merged_words, "own": team.words}[settings["words"]]
        team.memo[key] = look_up(team.documents, question.text, question.reader, settings, words,
                                 team.memo[settings["passage"]])
    return team.memo[key]


def run(data: Data, team: Team, settings: dict[str, str]) -> list[tuple]:
    return [(q, h, is_right(h, q)) for q in team.questions for h in [answer(data, team, q, settings)]]


def compare(data: Data, team: Team, before: dict[str, str], after: dict[str, str]) -> tuple[list, list]:
    """Questions that become right and questions that become wrong."""
    pairs = list(zip(run(data, team, before), run(data, team, after), strict=True))
    return [n[0] for o, n in pairs if n[2] and not o[2]], [n[0] for o, n in pairs if o[2] and not n[2]]


def advise_part(data: Data, plan: dict, part: str) -> dict:
    """Each shared value is tried against the teams' own value for this part, with the rest of the plan in place."""
    kept = plan | {part: {"mode": "team"}}
    options = []
    for value in SAME_VALUES[part]:
        fixed, broken = [], []
        for t in data.teams.values():
            own = settings_for(t, kept)
            f, b = compare(data, t, own, own | {part: value})
            fixed += f
            broken += b
        options.append({"value": value, "fixed": len(fixed), "broken": len(broken),
                        "brokenTeams": sorted({q.team for q in broken})})
    seen: dict[str, set] = {}
    entries = sorted((c for c in data.changes if c.part == part), key=lambda c: c.week)
    for c in entries:
        seen.setdefault(" ".join(c.fault.lower().split()), set()).add(c.team)
    repeated = max((len(v) for v in seen.values()), default=0)
    best = max((o for o in options if not o["broken"]), key=lambda o: o["fixed"], default=None)
    faults = len(seen)
    mode, value = "team", None
    if best is None:
        why = "Each shared value loses right answers somewhere."
    elif repeated >= 2:
        mode, value = "same", best["value"]
        why = f"One value loses no answer, and {repeated} teams each fixed the same fault."
    elif faults >= TUNED_OFTEN:
        why = f"Teams tune it for their own reasons: {faults} different faults last quarter."
    elif best["fixed"]:
        mode, value = "same", best["value"]
        why = "One value loses no answer and gains some."
    else:
        why = "Sharing it changes no answer, and no fault came up twice."
    return {"part": part, "mode": mode, "value": value, "why": why, "options": options, "faults": faults,
            "log": [{"week": c.week, "team": c.team, "fault": c.fault, "hours": c.hours} for c in entries]}


def _cause(data: Data, team: Team, question, settings: dict[str, str]) -> list[str]:
    """Shared parts that bring the right answer back when this one part returns to the team's own value."""
    return [p for p in PARTS if settings[p] != team.settings[p]
            and is_right(answer(data, team, question, settings | {p: team.settings[p]}), question)]


def _hit(hit, right: bool) -> dict:
    return {"doc": hit.doc, "title": hit.title, "passage": hit.passage, "match": math.floor(hit.match),
            "allowed": hit.allowed, "status": hit.status, "floor": hit.floor, "tried": hit.tried, "right": right}


def better_setting(data: Data, team: Team, plan: dict) -> dict | None:
    """For parts the team keeps: the one other value that gives more right answers and loses none."""
    now = settings_for(team, plan)
    best = None
    for part in PARTS:
        if plan[part]["mode"] == "same":
            continue
        for value in PARTS[part]:
            won, lost = compare(data, team, now, now | {part: value})
            must = sum(q.must for q in won)
            if won and not lost and (best is None or (must, len(won)) > (best["must"], best["fixed"])):
                shown = next((q for q in won if q.must), won[0])
                best = {"part": part, "from": now[part], "to": value, "fixed": len(won), "must": must,
                        "question": shown.text}
    return best


def evaluate(data: Data, plan: dict, owner_hours: float, request_hours: float) -> dict:
    shared = {p for p in PARTS if plan[p]["mode"] == "same"}
    teams = []
    for t in data.teams.values():
        settings = settings_for(t, plan)
        rows, fixed, broken, must, must_fixed, must_broken = [], 0, 0, 0, 0, 0
        for (q, old, was), (_, new, now) in zip(run(data, t, t.settings), run(data, t, settings), strict=True):
            state = "fixed" if now and not was else "broken" if was and not now else "right" if now else "wrong"
            fixed += state == "fixed"
            broken += state == "broken"
            must += q.must and not now
            must_fixed += q.must and state == "fixed"
            must_broken += q.must and state == "broken"
            rows.append({"n": q.n, "question": q.text, "reader": q.reader, "expect": q.expect, "contains": q.contains,
                         "must": q.must, "state": state, "own": _hit(old, was), "plan": _hit(new, now),
                         "cause": _cause(data, t, q, settings) if state == "broken" else []})
        teams.append({
            "team": t.name, "total": len(rows), "ownRight": sum(r["own"]["right"] for r in rows),
            "planRight": sum(r["plan"]["right"] for r in rows), "fixed": fixed, "broken": broken, "mustFailing": must,
            "mustFixed": must_fixed, "mustBroken": must_broken,
            "verdict": verdict(fixed, broken, must, must_fixed, len(rows)),
            "chance": chance(fixed, broken), "settings": settings, "ownSettings": t.settings, "questions": rows,
            "move": weeks_to_move(t.week_hours, t.work, t.move_hours) | {"hours": t.move_hours},
            "tip": better_setting(data, t, plan),
        })
    r = replay(data.changes, shared, owner_hours, request_hours)
    return {"teams": teams, "replay": asdict(r), "advice": [advise_part(data, plan, p) for p in PARTS],
            "shared": [p for p in PARTS if p in shared], "headline": headline(teams, r, shared)}


def headline(teams: list[dict], r: Replay, shared: set[str]) -> dict:
    by = {code: [t["team"] for t in teams if t["verdict"] == code] for code in ("stop", "worse", "few")}
    blocked = by["stop"] or by["worse"]
    code = "nothing" if not shared else "stop" if blocked else "bottleneck" if r.overloaded else "go"
    return by | {"code": code, "own": sum(t["ownRight"] for t in teams), "plan": sum(t["planRight"] for t in teams),
                 "total": sum(t["total"] for t in teams)}
