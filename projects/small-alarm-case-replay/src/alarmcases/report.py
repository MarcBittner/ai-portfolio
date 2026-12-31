"""Works the whole week through with one set of settings and words the result for the page."""

from functools import lru_cache

from .attacks import ATTACKS, Attack
from .engine import CAP_PER_DAY, JOIN_MINUTES, Case, Signal, gather, peak
from .rules import LINE, POINTS, RULES
from .week import make_week

DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
ANALYSTS = ("Analyst 1", "Analyst 2", "Analyst 3")
TUNABLE = ("powershell", "wrong_passwords", "new_place")
# The setting that looks good and loses an attack: (rule, its points, the line).
TEMPTING = ("powershell", 5, LINE)


def when(at: int) -> str:
    day, minute = divmod(at, 1440)
    name = DAY_NAMES[day % 7][:3]
    week = " next week" if day >= 7 else ""
    return f"{name} {minute // 60:02}:{minute % 60:02}{week}"


def span(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest:02} min"


def _holds(case: Case, ids: frozenset[int]) -> int | None:
    """The time the case shows this attack: it holds two of its signals. None if it never does."""
    hits = sorted(p.signal.at for p in case.parts if p.signal.id in ids)
    return max(case.opened_at, hits[1]) if len(hits) >= 2 else None


def _first_showing(cases: list[Case], attack: Attack, ids: frozenset[int]) -> tuple[int, int] | None:
    shown = [(at, n) for n, case in enumerate(cases) if case.entity == attack.target
             and (at := _holds(case, ids)) is not None]
    return min(shown, default=None)


@lru_cache(maxsize=1)
def _starting_cases() -> tuple[Case, ...]:
    return tuple(gather(make_week()[0], POINTS, LINE))


def _showing_signal(attack: Attack, ids: frozenset[int], points: dict[str, int], line: int) -> dict:
    """The signal of a missed attack that would have shown it, judged against the starting settings."""
    cases = list(_starting_cases())
    at, number = _first_showing(cases, attack, ids)
    mine = [p.signal for p in cases[number].parts if p.signal.id in ids and p.signal.at <= at]
    lost = max(mine, key=lambda s: (POINTS[s.rule] - points[s.rule], s.at))
    signal = lost if POINTS[lost.rule] > points[lost.rule] else max(mine, key=lambda s: s.at)
    rule = RULES[signal.rule]
    if points[rule.key] < rule.points:
        why = (f"This signal is now worth {points[rule.key]} points instead of {rule.points}, "
               f"so the score no longer reaches the line of {line}.")
    else:
        why = f"With the line at {LINE} this signal completed a case. The line is now {line}."
    return {"rule": rule.name, "when": when(signal.at), "points_before": rule.points,
            "points_now": points[rule.key], "why": why}


def _signal_row(part, case: Case, index: int, attack_ids: set[int]) -> dict:
    signal: Signal = part.signal
    rule = RULES[signal.rule]
    joined = index >= case.opening_count
    age = case.opened_at // 1440 + 1 - signal.day
    if part.quarters == 0:
        note = f"Counts nothing: this rule already counted {CAP_PER_DAY} times that day"
    elif joined:
        note = "Arrived after the case opened"
    elif age:
        note = "From the day before: counts half" if age == 1 else "Two days old: counts a quarter"
    else:
        note = "Counts in full"
    return {"when": when(signal.at), "rule": rule.name, "technique": rule.technique,
            "technique_name": rule.technique_name, "points": part.points, "note": note, "joined": joined,
            "attack": signal.id in attack_ids}


def _case_row(number: int, case: Case, line: int, truth: dict) -> dict:
    urgent = case.score >= line * 1.25
    limit = 60 if urgent else 240
    due = case.opened_at + limit
    newest = max(p.signal.at for p in case.parts)
    attack = next((a for a in ATTACKS if a.target == case.entity and _holds(case, truth[a.key]) is not None), None)
    ids = set(truth[attack.key]) if attack else set()
    return {
        "number": number + 1,
        "who": case.entity,
        "opened": when(case.opened_at),
        "score": case.score,
        "owner": ANALYSTS[number % len(ANALYSTS)],
        "limit": span(limit),
        "due": when(due),
        "left": span(due - newest) if newest < due else "none, the time ran out",
        "newest": when(newest),
        "attack": attack.name if attack else None,
        "signals": [_signal_row(p, case, i, ids) for i, p in enumerate(case.parts)],
    }


def work_week(rule: str = TEMPTING[0], value: int | None = None, line: int = LINE) -> dict:
    signals, truth = make_week()
    points = dict(POINTS)
    if value is not None:
        points[rule] = value
    cases = gather(signals, points, line)
    attacks = []
    for attack in ATTACKS:
        ids = truth[attack.key]
        own = [s for s in signals if s.id in ids]
        shown = _first_showing(cases, attack, ids)
        row = {
            "key": attack.key,
            "name": attack.name,
            "who": attack.target,
            "signals": len(own),
            "first_alarm": when(min(s.at for s in own)),
            "found": shown is not None,
            "found_at": when(shown[0]) if shown else None,
            "case": shown[1] + 1 if shown else None,
        }
        if not shown:
            row["best_score"] = peak([s for s in signals if s.entity == attack.target], points)
            row["showing"] = _showing_signal(attack, ids, points, line)
        attacks.append(row)
    days = [{"day": name,
             "alarms": sum(s.day == n for s in signals),
             "cases": sum(c.opened_at // 1440 + 1 == n for c in cases)}
            for n, name in enumerate(DAY_NAMES, 1)]
    return {
        "line": line,
        "alarms_total": len(signals),
        "alarms_per_day": round(len(signals) / 7),
        "cases_total": len(cases),
        "cases_per_day": round(len(cases) / 7),
        "starting_cases_total": len(_starting_cases()),
        "join_hours": JOIN_MINUTES // 60,
        "days": days,
        "attacks": attacks,
        "cases": [_case_row(n, c, line, truth) for n, c in enumerate(cases)],
    }


def settings() -> dict:
    return {
        "line": LINE,
        "cap": CAP_PER_DAY,
        "tempting": {"rule": TEMPTING[0], "points": TEMPTING[1], "line": TEMPTING[2]},
        "rules": [{"key": k, "name": RULES[k].name, "points": RULES[k].points,
                   "technique": RULES[k].technique,
                   "fired": sum(s.rule == k for s in make_week()[0])} for k in TUNABLE],
    }
