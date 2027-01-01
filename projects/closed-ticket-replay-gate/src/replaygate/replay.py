"""Replay the map on closed tickets and decide, step by step, who sends the answer."""
import re
from collections.abc import Callable
from functools import lru_cache
from math import floor

from .model import PERSON, Answer, Condition, Map, MapError, Settings, Step
from .stats import at_least, tickets_needed, worst_case
from .tickets import Dataset, Ticket

RECENT_DAYS = 14


@lru_cache(512)
def _pattern(words: tuple[str, ...]) -> re.Pattern:
    terms = [r"\s+".join(map(re.escape, w.lower().split())) for w in words if w.strip()]
    return re.compile(rf"(?<!\w)(?:{'|'.join(terms) or '(?!)'})(?!\w)")


def holds(c: Condition, t: Ticket) -> bool:
    if c.words:
        return bool(_pattern(tuple(c.words)).search(t.text))
    return t.fields.get(c.field, "") == c.value


def full_conditions(m: Map, s: Step) -> list[Condition]:
    return (m.step(s.exception_of).when if s.exception_of else []) + s.when


def router(m: Map) -> Callable[[Ticket], Step | None]:
    """First matching step wins; its exceptions are tried before it, the one with most conditions first."""
    order = []
    for s in m.steps:
        if s.exception_of is None:
            own = [e for e in m.steps if e.exception_of == s.id]
            order += sorted(own, key=lambda e: -len(e.when)) + [s]
    tests = [(s, full_conditions(m, s)) for s in order]
    return lambda t: next((s for s, when in tests if all(holds(c, t) for c in when)), None)


def route(m: Map, t: Ticket) -> Step | None:
    return router(m)(t)


def check_map(m: Map, answers: list[Answer], d: Dataset) -> None:
    if not m.steps:
        raise MapError("The map has no step. Add one before the replay.")
    ids = [s.id for s in m.steps]
    if len(set(ids)) < len(ids):
        raise MapError("Two steps have the same id.")
    tops = {s.id for s in m.steps if s.exception_of is None}
    names = {a.name for a in answers} | {PERSON}
    for s in m.steps:
        if s.answer not in names:
            raise MapError(f'"{s.answer}" is not one of the known answers.')
        if s.exception_of is not None and s.exception_of not in tops:
            raise MapError("An exception belongs to a step that is not in the map.")
        if s.exception_of is not None and not s.when:
            raise MapError("An exception needs at least one condition.")
        for c in s.when:
            if c.words:
                if not all(w.strip() and len(w) <= 60 for w in c.words):
                    raise MapError("A word to look for is empty or longer than 60 characters.")
            elif c.field in d.after_reply:
                raise MapError(f'"{c.field}" is filled in after the reply, so no automation can use it.')
            elif c.field not in d.fields:
                raise MapError(f'The tickets have no field "{c.field}".')


def pct(x: float) -> str:
    """Halves round up, as in the browser."""
    n = floor(x * 100 + 0.5 + 1e-9) if x >= 0.1 else floor(x * 1000 + 0.5 + 1e-9) / 10
    return f"{n:g}%"


def judge(checked: int, wrong: int, minutes: float, answer: str, risk: str, s: Settings,
          recent: tuple[int, int] = (0, 0)) -> dict:
    """Who sends: the automation alone, a person who approves the draft, or a person who writes it."""
    limit, rate = s.limit(risk), wrong / checked if checked else 0.0
    worst = worst_case(wrong, checked)
    out = {"rate": rate, "worst": worst, "limit": limit, "needed": 0, "saves": 0.0}
    alone = (1 - rate) * minutes - rate * s.rework_minutes
    review = (1 - rate) * minutes - s.review_minutes
    if answer == PERSON:
        return out | {"mode": "person", "reason": "The map hands these tickets to a person."}
    if risk == "restricted":
        return out | {"mode": "person", "reason": "Restricted answers stay with a person, however good the replay looks."}
    if not checked:
        return out | {"mode": "approve", "needed": tickets_needed(0, 0, limit),
                      "reason": "None of the tickets kept back reaches this step, so nothing is proved yet."}
    new_checked, new_wrong = recent
    if worst <= limit and new_wrong and at_least(new_wrong, new_checked, limit) <= 0.01:
        return out | {"mode": "approve" if review > 0 else "person", "saves": max(0.0, review),
                      "reason": f"Good over the whole time, but in the last {RECENT_DAYS} days {new_wrong} of "
                                f"{new_checked} were wrong. Older tickets do not make up for that."}
    if worst <= limit:
        if alone >= review:
            return out | {"mode": "alone", "saves": alone,
                          "reason": f"At worst {pct(worst)} wrong, within the {pct(limit)} limit."}
        return out | {"mode": "approve", "saves": review,
                      "reason": f"Within the {pct(limit)} limit, but putting wrong replies right costs more time "
                                "than reading every draft."}
    if review <= 0:
        return out | {"mode": "person", "reason": "The draft saves no time: reading it takes as long as it wins."}
    if rate < limit:
        more = tickets_needed(wrong, checked, limit)
        return out | {"mode": "approve", "saves": review, "needed": more,
                      "reason": f"{wrong} wrong of {checked} does not prove {pct(limit)} yet. "
                                f"{more} more without an error would."}
    return out | {"mode": "approve", "saves": review,
                  "reason": f"{pct(rate)} were wrong; the limit is {pct(limit)}. Find out why before it sends alone."}


def run(d: Dataset, m: Map, answers: list[Answer], s: Settings) -> dict:
    check_map(m, answers, d)
    risk = {a.name: a.risk for a in answers}
    send_to = router(m)
    at: dict[str, list[int]] = {step.id: [] for step in m.steps}
    nobody = 0
    for i, t in enumerate(d.tickets):
        step = send_to(t)
        if step:
            at[step.id].append(i)
        else:
            nobody += 1
    span = d.tickets[-1].day - d.tickets[0].day + 1
    months = span / 30 if d.dated and span >= 14 else None
    paths, total = [], {"checked": 0, "wrong": 0, "wrong_if_all_sent": 0.0, "wrong_with_gate": 0.0,
                        "hours_saved": 0.0, "alone_a_month": 0.0}
    for step in shown_order(m):
        _, check = d.split(at[step.id])
        counted = [] if step.answer == PERSON else check
        bad = [t for t in counted if t.did != step.answer]
        a_month = len(at[step.id]) / (months or 1)
        minutes = sum(t.minutes for t in check) / len(check) if check else 0.0
        fresh = [t for t in counted if d.dated and t.day > d.tickets[-1].day - RECENT_DAYS]
        recent = len(fresh), sum(t.did != step.answer for t in fresh)
        v = judge(len(counted), len(bad), minutes, step.answer, risk.get(step.answer, "account"), s, recent)
        paths.append({
            "id": step.id, "exception_of": step.exception_of, "when": step.say(), "answer": step.answer,
            "risk": risk.get(step.answer), "tickets": len(at[step.id]), "a_month": a_month, "checked": len(counted),
            "wrong": len(bad), "recent": {"checked": recent[0], "wrong": recent[1]},
            "minutes": minutes,
            "strip": "".join("x" if t.did != step.answer else "." for t in counted),
            "examples": [{"id": t.id, "message": t.masked[:600], "did": t.did} for t in bad[:6]], **v})
        total["checked"] += len(counted)
        total["wrong"] += len(bad)
        total["wrong_if_all_sent"] += v["rate"] * a_month
        total["hours_saved"] += v["saves"] * a_month / 60
        if v["mode"] == "alone":
            total["wrong_with_gate"] += v["rate"] * a_month
            total["alone_a_month"] += a_month
    return {"paths": paths, "totals": total, "tickets": len(d.tickets), "no_step": nobody, "monthly": months is not None,
            "skipped": d.skipped, "timed": d.timed}


def shown_order(m: Map) -> list[Step]:
    return [x for s in m.steps if s.exception_of is None
            for x in [s, *(e for e in m.steps if e.exception_of == s.id)]]
