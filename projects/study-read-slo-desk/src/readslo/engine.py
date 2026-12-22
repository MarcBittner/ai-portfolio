"""Error budgets, burn rates, alerting and the release gate. Deterministic: the same scenario gives the same numbers."""

from .domain import CHANGES, HISTORY_BAD, HOSPITALS, SCENARIOS, SLOS

WINDOW_DAYS = 28
NIGHT_SHARE = 0.15
DAY_PER_HOUR = sum(h[1] for h in HOSPITALS.values())
STUDIES_28D = round(DAY_PER_HOUR * WINDOW_DAYS * (12 + 12 * NIGHT_SHARE))
FAST_BURN = 14.4
MIN_BAD = 3
URGENT_WAIT_LIMIT_MIN = 5


def bad_count(scenario: str, slo: str, hospital: str, minutes: float, night: bool = False) -> float:
    hit = SCENARIOS[scenario]["hits"].get(slo, {}).get(hospital, 0.0)
    rate = HOSPITALS[hospital][1] / 60 * (NIGHT_SHARE if night else 1)
    return hit * rate * min(minutes, SCENARIOS[scenario]["started_min_ago"])


def window(scenario: str, slo: str, minutes: int, night: bool = False) -> tuple[float, float]:
    total = DAY_PER_HOUR / 60 * (NIGHT_SHARE if night else 1) * minutes
    bad = sum(bad_count(scenario, slo, h, minutes, night) for h in HOSPITALS)
    return bad, total


def burn(bad: float, total: float, target: float) -> float:
    return (bad / total) / (1 - target) if total else 0.0


def alert(bad_long: float, total_long: float, bad_short: float, total_short: float, target: float) -> dict:
    """Two-window burn-rate page, plus the low-volume guard: a ratio alone is not enough at a few studies an hour."""
    ratio_fires = burn(bad_long, total_long, target) > FAST_BURN and burn(bad_short, total_short, target) > FAST_BURN
    enough = bad_long >= MIN_BAD
    return {"textbook_pages": ratio_fires, "pages": ratio_fires and enough}


def slo_status(scenario: str, slo: str) -> dict:
    target = SLOS[slo]["target"]
    allowed = STUDIES_28D * (1 - target)
    now_bad = sum(bad_count(scenario, slo, h, 24 * 60) for h in HOSPITALS)
    spent = HISTORY_BAD[slo] + now_bad
    b1h, t1h = window(scenario, slo, 60)
    b5, t5 = window(scenario, slo, 5)
    return {
        "id": slo,
        **SLOS[slo],
        "met_pct": round(100 * (1 - spent / STUDIES_28D), 3),
        "allowed_bad": round(allowed),
        "spent_bad": round(spent),
        "budget_left_pct": round(100 * (1 - spent / allowed)),
        "burn_1h": round(burn(b1h, t1h, target), 1),
        "burn_5m": round(burn(b5, t5, target), 1),
        "paging": alert(b1h, t1h, b5, t5, target)["pages"],
    }


def hospital_status(scenario: str, hospital: str) -> dict:
    name, per_hour, urgent_share = HOSPITALS[hospital]
    sc = SCENARIOS[scenario]
    steps, waiting = {}, 0.0
    for slo in SLOS:
        hit = sc["hits"].get(slo, {}).get(hospital, 0.0)
        steps[slo] = "down" if hit >= 0.9 else "slow" if hit else "ok"
        waiting += bad_count(scenario, slo, hospital, sc["started_min_ago"])
    waiting = round(waiting)
    urgent = round(waiting * urgent_share)
    oldest = sc["started_min_ago"] if urgent else 0
    return {
        "id": hospital,
        "name": name,
        "studies_per_hour": per_hour,
        "steps": steps,
        "waiting": waiting,
        "urgent_waiting": urgent,
        "oldest_urgent_min": oldest,
        "page_for_patient": oldest > URGENT_WAIT_LIMIT_MIN,
    }


def snapshot(scenario: str) -> dict:
    sc = SCENARIOS[scenario]
    hospitals = [hospital_status(scenario, h) for h in HOSPITALS]
    slos = [slo_status(scenario, s) for s in SLOS]
    affected = [h for h in hospitals if h["waiting"]]
    urgent = sum(h["urgent_waiting"] for h in hospitals)
    if affected:
        headline = (
            f"{len(affected)} of {len(hospitals)} hospitals affected, "
            f"{sum(h['waiting'] for h in hospitals)} studies delayed, {urgent} of them urgent"
        )
        level = "bad"
    elif sc.get("degraded"):
        headline, level = f"Degraded, nobody blocked: {sc['degraded']}", "warn"
    else:
        headline, level = "Every hospital's studies can be read", "good"
    return {
        "scenario": scenario,
        "headline": headline,
        "level": level,
        "broken": sc["broken"],
        "first_action": sc["first_action"],
        "started_min_ago": sc["started_min_ago"],
        "hospitals": hospitals,
        "slos": slos,
        "paging": [s["name"] for s in slos if s["paging"]]
        + [f"Urgent study waiting: {h['name']}" for h in hospitals if h["page_for_patient"]],
    }


def release_gate(scenario: str, change: str, is_fix: bool | None = None) -> dict:
    ch = CHANGES[change]
    fix = ch["fix"] if is_fix is None else is_fix
    touched = [slo_status(scenario, s) for s in ch["slos"]]
    worst = min(touched, key=lambda s: s["budget_left_pct"])
    left = worst["budget_left_pct"]
    incident = bool(SCENARIOS[scenario]["hits"]) or bool(SCENARIOS[scenario].get("degraded"))
    if incident and not fix:
        decision, why = "HOLD", "An incident is open. Only a change that fixes it may ship."
    elif left <= 0 and not fix:
        decision, why = "HOLD", f"The budget for '{worst['name']}' is used up ({left}% left). Reliability fixes only."
    elif left <= 25 or (left <= 0 and fix) or incident:
        decision, why = "SHIP TO ONE HOSPITAL FIRST", (
            f"'{worst['name']}' has {left}% of its budget left"
            + (" and an incident is open" if incident else "")
            + ". Release in working hours, watch one hour, then continue."
        )
    else:
        decision, why = "SHIP", f"Lowest budget this change can hurt is '{worst['name']}' with {left}% left."
    return {
        "decision": decision,
        "why": why,
        "change": ch["label"],
        "reliability_fix": fix,
        "checked": [{"name": s["name"], "budget_left_pct": s["budget_left_pct"]} for s in touched],
    }


def night_example() -> list[dict]:
    """Overnight volume, where one slow study looks like a catastrophe to a ratio alert."""
    target = SLOS["worklist"]["target"]
    per_hour = DAY_PER_HOUR * NIGHT_SHARE
    rows = []
    for label, bad in (("One study late at 3 a.m.", 1), ("Five studies late at 3 a.m.", 5)):
        a = alert(bad, per_hour, bad, per_hour / 12, target)
        rows.append({"case": label, "burn": round(burn(bad, per_hour, target), 1), **a})
    return rows


def messages(scenario: str) -> dict:
    snap, sc = snapshot(scenario), SCENARIOS[scenario]
    names = [h["name"] for h in snap["hospitals"] if h["waiting"]]
    budgets = ", ".join(f"{s['name']}: {s['budget_left_pct']}%" for s in snap["slos"])
    open_item = "no incident open" if scenario == "normal" else f"open for {sc['started_min_ago']} minutes"
    handoff = "\n".join(
        [
            f"HANDOFF to Australia: {sc['label']} ({open_item})",
            f"State: {snap['headline']}.",
            f"What is broken: {sc['broken']}",
            f"Affected: {', '.join(names) or 'no hospital has delayed studies'}.",
            f"Next action: {sc['first_action']}",
            f"Error budget left (28 days): {budgets}.",
            f"Paging now: {'; '.join(snap['paging']) or 'nothing'}.",
        ]
    )
    return {"clinical": sc["clinical"], "handoff": handoff}
