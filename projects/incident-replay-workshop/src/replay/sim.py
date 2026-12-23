"""Stateless replay: the same list of actions always gives the same timeline."""

from .scenarios import ACTIONS, DEFAULT_EFFECTS, PAGE_MINUTE, SCENARIOS, SLO

BASELINE = 0.0002
RECOVERY_MINUTES = 2
MAX_STEPS = 30


def month_budget(scenario):
    return scenario["requests_per_minute"] * 60 * 24 * 30 * (1 - SLO)


def replay(scenario_id, steps):
    """steps: list of (action_id, minutes). Returns the timeline, error series and totals."""
    sc = SCENARIOS[scenario_id]
    now = PAGE_MINUTE
    fixed_at = None
    modifiers = []
    events = [{"minute": 0, "kind": "start", "text": f"Errors start on {sc['service']}."},
              {"minute": PAGE_MINUTE, "kind": "page", "text": f"{sc['severity']} page: {sc['title']}."}]
    taken = []
    for action, minutes in steps[:MAX_STEPS]:
        if fixed_at is not None and ACTIONS[action]["group"] != "Tell people":
            continue
        began, now = now, now + minutes
        taken.append(action)
        note = ""
        if action in sc["clues"]:
            note = sc["clues"][action]
        elif action == sc["fix"]:
            fixed_at = now
            note = "Errors fall."
        elif ACTIONS[action]["group"] == "Change":
            effect = sc["effects"].get(action) or DEFAULT_EFFECTS.get(action)
            if effect:
                end = now + effect["lasts"] if effect["lasts"] else None
                modifiers.append((now, end, effect["factor"]))
                note = effect["note"]
            else:
                note = "No change in the error rate."
        events.append({"minute": now, "began": began, "kind": action, "text": ACTIONS[action]["label"], "note": note})

    resolved = fixed_at + RECOVERY_MINUTES if fixed_at is not None else None
    end = max(now, resolved or now)
    series = []
    for minute in range(end + 1):
        rate = sc["bad_rate"]
        for start, stop, factor in modifiers:
            if minute >= start and (stop is None or minute < stop):
                rate *= factor
        if fixed_at is not None and minute >= fixed_at:
            left = max(0.0, 1 - (minute - fixed_at) / RECOVERY_MINUTES)
            rate = BASELINE + (rate - BASELINE) * left
        series.append(round(min(rate, 1.0), 5))
    errors = sum(series) * sc["requests_per_minute"]
    if resolved is not None:
        events.append({"minute": resolved, "kind": "resolved", "text": "Error rate is back to normal."})
    events.sort(key=lambda e: e["minute"])
    return {
        "scenario": scenario_id,
        "minute": end,
        "resolved_minute": resolved,
        "taken": taken,
        "events": events,
        "series": series,
        "failed_requests": round(errors),
        "budget_spent_pct": round(100 * errors / month_budget(sc), 2),
        "burn_rate": round(series[-1] / (1 - SLO), 1),
        "cause": sc["cause"] if resolved is not None else None,
    }


def manual_steps(actions):
    return [(a, ACTIONS[a]["minutes"]) for a in actions]
