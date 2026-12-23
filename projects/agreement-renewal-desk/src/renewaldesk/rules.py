from datetime import date

from .data import AS_OF

STAGES = {"Qualify": 0.2, "Design": 0.4, "Propose": 0.6, "Commit": 0.9}
# Illustrative assumptions, not any vendor's price list.
TERM_DISCOUNT = {3: 0.08, 5: 0.12}
RENEWAL_WINDOW_DAYS = 180
LOW_ADOPTION = 0.6
HIGH_ADOPTION = 0.85
ROLLOUT_STEP = 0.15


def adoption(suites: list[dict]) -> float:
    total = sum(s["value"] for s in suites)
    return sum(s["value"] * s["used"] / s["bought"] for s in suites) / total


def annual_value(suites: list[dict]) -> int:
    return sum(s["value"] for s in suites)


def days_to_renewal(suites: list[dict], today: date = AS_OF) -> int:
    return (min(s["ends"] for s in suites) - today).days


def play(suites: list[dict]) -> dict:
    used = adoption(suites)
    days = days_to_renewal(suites)
    dates = len({s["ends"] for s in suites})
    if days <= RENEWAL_WINDOW_DAYS and used < LOW_ADOPTION:
        return {"name": "Rescue renewal", "rank": 0,
                "why": f"Renews in {days} days with only {used:.0%} of licences in use.",
                "next": "Agree a rollout plan with the customer before quoting the renewal."}
    if len(suites) >= 3 and dates >= 3:
        return {"name": "Move to one agreement", "rank": 1,
                "why": f"{len(suites)} suites on {dates} different end dates.",
                "next": "Propose one enterprise agreement with a single renewal date."}
    if days <= RENEWAL_WINDOW_DAYS:
        return {"name": "Renew", "rank": 2,
                "why": f"Renews in {days} days, {used:.0%} in use.",
                "next": "Confirm quantities and book the renewal review."}
    if used >= HIGH_ADOPTION:
        return {"name": "Expand", "rank": 3,
                "why": f"{used:.0%} of licences in use.",
                "next": "Scope the next suite with the account executive and engineer."}
    return {"name": "Drive adoption", "rank": 4,
            "why": f"{used:.0%} of licences in use, {days} days to renewal.",
            "next": "Schedule onboarding sessions for the unused licences."}


def agreement(suites: list[dict], term: int, growth: int) -> dict:
    today_annual = annual_value(suites)
    annual = round(today_annual * (1 + growth / 100) * (1 - TERM_DISCOUNT[term]))
    return {"term": term, "growth": growth, "annual_today": today_annual, "annual": annual,
            "total": annual * term, "end_dates_today": len({s["ends"] for s in suites})}


def forecast(pipeline: dict[str, str], amounts: dict[str, int], target: int) -> dict:
    weighted = round(sum(amounts[a] * STAGES[stage] for a, stage in pipeline.items()))
    return {"target": target, "weighted": weighted, "gap": max(target - weighted, 0),
            "committed": sum(amounts[a] for a, stage in pipeline.items() if stage == "Commit"),
            "open": sum(amounts[a] for a in pipeline)}


def brief(name: str, executive: str, suites: list[dict]) -> str:
    p = play(suites)
    worst = min(suites, key=lambda s: s["used"] / s["bought"])
    idle = worst["bought"] - worst["used"]
    first = min(s["ends"] for s in suites)
    return (
        f"Meeting brief for the {executive}, {name}\n\n"
        f"Today: ${annual_value(suites):,} a year across {len(suites)} "
        f"suite{'s' if len(suites) != 1 else ''}. {adoption(suites):.0%} of what you pay for is in use.\n"
        f"Largest gap: {worst['name']}, {idle:,} licences bought and not in use.\n"
        f"First end date: {first:%B} {first.day}, {first.year}.\n\n"
        f"What we propose: {p['next']}\n"
        f"Decision we need from you: name an owner for the {worst['name']} rollout."
    )
