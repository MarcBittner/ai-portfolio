"""One invented afternoon. The state is the list of actions taken, so visitors never share or overwrite each other's run."""

from datetime import datetime, timedelta

from .slo import BY_KEY, SERVICES, budget_spent, firing, gate

HISTORY_MIN = 4320
START = datetime(2026, 3, 17, 13, 45)
DEPLOY_AT = 25  # minutes before START
MINUTES = {"restart": 10, "scale": 10, "rollback": 35}
ACTIONS = {
    "restart": "Restart the pods",
    "scale": "Add more pods",
    "rollback": "Roll back to v2.40",
}
BAD = 0.048


def clock(offset: int) -> str:
    return (START + timedelta(minutes=offset)).strftime("%H:%M")


def clean(actions: list[str]) -> list[str]:
    out = []
    for a in actions:
        if a in ACTIONS and a not in out and "rollback" not in out:
            out.append(a)
    return out


def elapsed(actions: list[str]) -> int:
    return sum(MINUTES[a] for a in actions)


def _conversion(actions: list[str]) -> list[float]:
    base = BY_KEY["conversion-api"].baseline
    series = [base] * (HISTORY_MIN - DEPLOY_AT) + [BAD] * DEPLOY_AT
    level = BAD
    for a in actions:
        if a == "restart":
            series += [base] * 3 + [level] * (MINUTES[a] - 3)
        elif a == "scale":
            level = BAD * 1.9
            series += [level] * MINUTES[a]
        else:
            series += [level] * 2 + [base] * (MINUTES[a] - 2)
    return series


def series_for(key: str, actions: list[str]) -> list[float]:
    if key == "conversion-api":
        return _conversion(actions)
    s, now = BY_KEY[key], HISTORY_MIN + elapsed(actions)
    if key == "attribution-worker":
        # A node patch two days ago left one consumer short: a slow burn worth a ticket, not a page.
        return [s.budget_ratio * 1.6] * now
    return [s.baseline] * now


def evidence(actions: list[str]) -> dict:
    fixed = "rollback" in actions
    scaled = "scale" in actions and not fixed
    pods = 12 if "scale" in actions else 6
    pool = 10 if fixed else 40
    log = [f"{clock(-DEPLOY_AT)} deploy conversion-api v2.41: 'raise DB pool size per pod from 10 to 40'"]
    if fixed:
        log.append(f"{clock(elapsed(actions[:-1]))} rollback to v2.40: pool size back to 10, pods replaced")
    else:
        log += [
            f"{clock(-23)} postgres: FATAL: remaining connection slots are reserved",
            f"{clock(-22)} conversion-api: PoolTimeout: no connection after 3.0s, POST /v1/conversions -> 503",
        ]
        if "restart" in actions:
            log.append(f"{clock(elapsed(actions[:actions.index('restart')]) + 3)} restarted pods reconnected, errors back within 3 minutes")
        if scaled:
            log.append(f"{clock(elapsed(actions[:actions.index('scale')]))} 6 new pods each asked for 40 connections; 503s nearly doubled")
    return {
        "deploy": {"version": "v2.40" if fixed else "v2.41", "pods": pods},
        "database": {"wanted": pods * pool, "limit": 200},
        "queue_lag": 1800,
        "log": log,
    }


def _service(key: str, actions: list[str]) -> dict:
    s, series = BY_KEY[key], series_for(key, actions)
    alerts, spent = firing(series, s), budget_spent(series, s)
    verdict, reason = gate(spent, alerts)
    return {
        "key": s.key, "name": s.name, "squad": s.squad, "sli": s.sli, "target": s.target,
        "error_ratio_5m": sum(series[-5:]) / 5, "budget_left": round(1 - spent, 4),
        "alerts": alerts, "gate": verdict, "reason": reason,
    }


def view(actions: list[str]) -> dict:
    actions = clean(actions)
    services = [_service(s.key, actions) for s in SERVICES]
    conv = series_for("conversion-api", actions)
    return {
        "now": clock(elapsed(actions)),
        "actions": actions,
        "available": {} if "rollback" in actions else {k: v for k, v in ACTIONS.items() if k not in actions},
        "services": services,
        "chart": {"from": clock(elapsed(actions) - 89), "to": clock(elapsed(actions)), "values": conv[-90:]},
        "evidence": evidence(actions),
    }


def incident_record(actions: list[str]) -> str:
    actions = clean(actions)
    s = BY_KEY["conversion-api"]
    series = _conversion(actions)
    incident = series[HISTORY_MIN - DEPLOY_AT:]
    lost = round(sum(max(e - s.baseline, 0) for e in incident) * s.per_minute)
    used = sum(incident) / (s.budget_ratio * 30 * 1440)
    mitigated = "rollback" in actions
    lines = [
        "INCIDENT RECORD (draft)",
        "Service: Conversion tracking API. Squad: Tracking.",
        f"Status: {'mitigated' if mitigated else 'OPEN'} at {clock(elapsed(actions))} ET",
        f"Started: {clock(-DEPLOY_AT)} ET, with change v2.41 (database pool per pod 10 to 40)",
        f"Impact: about {lost:,} conversion postbacks rejected. Partners' commissions depend on these.",
        f"Error budget: this incident used {used:.0%} of the 30-day budget; {1 - budget_spent(series, s):.0%} is left.",
        "Cause: 6 pods x 40 connections = 240, over the database limit of 200.",
        "Actions taken: " + (", ".join(ACTIONS[a] for a in actions) or "none yet"),
        "Follow-up:",
        "  1. Replay rejected postbacks from the edge logs and reconcile before the next payout run.",
        "  2. CI check: pods x pool size must stay under the database connection limit.",
        "  3. Canary database config changes to one pod for 15 minutes.",
    ]
    return "\n".join(lines)
