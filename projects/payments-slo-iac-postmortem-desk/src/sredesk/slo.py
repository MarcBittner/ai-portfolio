from __future__ import annotations

import math
import random

HOURS = 720
SERVICES = {
    "card-authorization": {"target": 99.95, "sli": "authorizations answered correctly in under 800 ms / authorizations received", "rps": 42},
    "virtual-card-issuing": {"target": 99.9, "sli": "card-create calls that return a usable card number / card-create calls", "rps": 9},
    "expense-sync": {"target": 99.5, "sli": "expense records visible in the bank feed within 15 min / records posted", "rps": 25},
}
SCENARIOS = {
    "quiet": {"title": "A normal month", "service": None, "start": 0, "hours": 0, "bad": 0.0},
    "bad-deploy": {"title": "Issuer-gateway timeout shortened in a release", "service": "card-authorization", "start": 700, "hours": 1, "bad": 0.05},
    "connection-exhaustion": {"title": "Database connections exhausted at month-end batch", "service": "virtual-card-issuing", "start": 690, "hours": 11, "bad": 0.012},
}
PAGE = {"long": 6, "short": 1, "burn": 14.4}
TICKET = {"long": 72, "short": 6, "burn": 1.0}


def hourly(service: str, scenario: str) -> list[tuple[int, int]]:
    cfg = SERVICES[service]
    rnd = random.Random(f"{service}:{scenario}")
    sc = SCENARIOS[scenario]
    out = []
    for h in range(HOURS):
        total = int(cfg["rps"] * 3600 * (0.55 + 0.45 * math.sin(math.pi * ((h % 24) - 5) / 14) ** 2 if 5 <= h % 24 <= 19 else 0.4))
        rate = (100 - cfg["target"]) / 100 * rnd.uniform(0.15, 0.55)
        if sc["service"] == service and sc["start"] <= h < sc["start"] + sc["hours"]:
            rate += sc["bad"]
        out.append((total, int(total * rate)))
    return out


def window(series: list[tuple[int, int]], hours: int) -> tuple[int, int]:
    tail = series[-hours:]
    return sum(t for t, _ in tail), sum(b for _, b in tail)


def burn(series: list[tuple[int, int]], hours: int, target: float) -> float:
    total, bad = window(series, hours)
    return round((bad / total) / ((100 - target) / 100), 2) if total else 0.0


def alerts(series: list[tuple[int, int]], target: float) -> list[dict]:
    out = []
    for name, cfg in (("page", PAGE), ("ticket", TICKET)):
        long_b, short_b = burn(series, cfg["long"], target), burn(series, cfg["short"], target)
        out.append({"severity": name, "long_window_h": cfg["long"], "short_window_h": cfg["short"], "threshold": cfg["burn"],
                    "burn_long": long_b, "burn_short": short_b, "firing": long_b >= cfg["burn"] and short_b >= cfg["burn"]})
    return out


def at_hour(scenario: str) -> int:
    sc = SCENARIOS[scenario]
    return sc["start"] + sc["hours"] if sc["service"] else HOURS


def report(scenario: str) -> dict:
    now = at_hour(scenario)
    services = []
    for sid, cfg in SERVICES.items():
        full = hourly(sid, scenario)
        s = full[:now]
        allowed = sum(t for t, _ in full) * (100 - cfg["target"]) / 100
        total, bad = sum(t for t, _ in s), sum(b for _, b in s)
        remaining = round(100 * (1 - bad / allowed), 1)
        daily, used = [], 0
        for d in range(0, now, 24):
            used += sum(b for _, b in s[d:d + 24])
            daily.append(round(100 * (1 - used / allowed), 1))
        firing = alerts(s, cfg["target"])
        services.append({"service": sid, "target": cfg["target"], "sli_definition": cfg["sli"], "sli": round(100 * (1 - bad / total), 3),
                         "budget_remaining_pct": remaining, "bad_events": bad, "total_events": total, "daily_budget_remaining": daily,
                         "alerts": firing, "status": "exhausted" if remaining < 0 else "burning" if any(a["firing"] for a in firing) else "healthy"})
    return {"scenario": scenario, "title": SCENARIOS[scenario]["title"], "evaluated_at_hour": now, "window_days": 30, "services": services}
