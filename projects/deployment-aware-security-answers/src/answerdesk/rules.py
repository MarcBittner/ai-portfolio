"""The decisions: is an answer true here, does a deployment pass, when does a team finish."""
from datetime import date, timedelta

from .data import FACTS, MODELS, RULES, SAYS


def false_claims(claims: dict[str, str], model: str) -> list[dict]:
    return [{"draft": SAYS[key][code], "truth": SAYS[key][FACTS[key][model]]}
            for key, code in claims.items() if FACTS[key][model] != code]


def stale(approved: date, max_age_days: int | None, today: date) -> bool:
    return max_age_days is not None and (today - approved).days > max_age_days


def fit(rules_in_force: list[str]) -> list[dict]:
    rows = []
    for model, info in MODELS.items():
        fails = [{"rule": RULES[r][0], "because": SAYS[RULES[r][1]][FACTS[RULES[r][1]][model]]}
                 for r in rules_in_force if FACTS[RULES[r][1]][model] not in RULES[r][2]]
        rows.append({"model": model, "name": info["name"], "weeks": info["weeks"], "fails": fails})
    return rows


def add_workdays(day: date, n: int) -> date:
    step = timedelta(days=1 if n >= 0 else -1)
    while n:
        day += step
        if day.weekday() < 5:
            n -= step.days
    return day


def work_day(queue: list[dict]) -> list[dict]:
    """One working day. Each team works on its first request, and beside it on an escalated one. Returns what is done."""
    busy, writing, finished = set(), set(), []
    for r in sorted(queue, key=lambda r: not r["escalated"]):
        if r["needs"] in writing or (not r["escalated"] and r["team"] in busy):
            continue
        if not r["escalated"]:
            busy.add(r["team"])
        writing.add(r["needs"])
        r["left"] -= 1
        if r["left"] == 0:
            finished.append(r)
    return finished


def schedule(queue: list[dict], today: date) -> dict[int, date]:
    """Last working day of each request: the real working days played ahead, so a date shown is the date kept."""
    left, finish, day = [dict(r) for r in queue], {}, today
    while left:
        done = {r["needs"] for r in work_day(left)}
        finish |= {r["id"]: day for r in left if r["needs"] in done}
        left = [r for r in left if r["needs"] not in done]
        day = add_workdays(day, 1)
    return finish
