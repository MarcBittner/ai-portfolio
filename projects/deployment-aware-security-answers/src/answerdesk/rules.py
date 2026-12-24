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


def schedule(queue: list[dict], today: date) -> dict[int, date]:
    """Last working day of each request. A team takes requests in order; an escalated one runs beside the queue."""
    used: dict[str, int] = {}
    finish = {}
    for r in queue:
        if r["escalated"]:
            days = r["left"]
        else:
            days = used[r["team"]] = used.get(r["team"], 0) + r["left"]
        finish[r["id"]] = add_workdays(today, days - 1)
    return finish
