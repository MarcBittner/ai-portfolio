"""Stage, risk, incentive and capacity rules. Stages come from facts, so nobody can mark one done by hand."""

GO_LIVE_DAY = 42
PILOT_DAYS = 90
ADS_HOURS = 32
HOURS = {"onboarding": 14, "pilot": 8, "converted": 4}
NEW_PRODUCT_HOURS = 6


def exit_criteria(a: dict, match_bar: float) -> list[dict]:
    files = [r for r in a["requests"] if r["who"].startswith("Client")]
    checks = [
        ("Kickoff", "Executive sponsor named", a["sponsor"]),
        ("Kickoff", "Success measure agreed in writing", a["measure"]),
        ("Client data", "Every client request received", all(r["received"] for r in files)),
        ("Claim mapping", f"At least {match_bar:g}% of remittance claims matched", a["match"] >= match_bar),
        ("Go-live readiness", "Operations team staffed", a["ops_staffed"]),
        ("Go-live readiness", "Client billing team trained", a["trained"]),
    ]
    return [{"stage": s, "text": t, "met": bool(m)} for s, t, m in checks]


def assess(a: dict, match_bar: float) -> dict:
    criteria = exit_criteria(a, match_bar)
    blocker = next((c for c in criteria if not c["met"]), None)
    live = a["live_day"] is not None and blocker is None
    pace = None
    if live:
        days_live = a["day"] - a["live_day"]
        pace = a["recovered"] / (a["target"] * min(days_live, PILOT_DAYS) / PILOT_DAYS) if days_live > 0 else 0.0
        if a["recovered"] >= a["target"]:
            stage, status, why = "Converted", "good", "Contract target met: propose the next product"
        elif days_live >= PILOT_DAYS:
            stage, status, why = "Pilot", "bad", "Pilot window closed short of the contract target"
        elif pace >= 0.9:
            stage, status, why = "Pilot", "good", "Recovery on pace for the contract target"
        else:
            stage, status, why = "Pilot", "bad", f"Recovery at {pace:.0%} of pace: renewal at risk"
    else:
        stage = blocker["stage"] if blocker else "Ready to go live"
        left = GO_LIVE_DAY - a["day"]
        need = blocker["text"] if blocker else "Set the go-live date"
        status = "bad" if left < 0 else "warn" if left <= 10 else "good"
        clock = f"{-left} days past go-live date" if left < 0 else f"{left} days to go-live date"
        why = f"{clock}. Next: {need}"
    return {**a, "stage": stage, "status": status, "why": why, "live": live,
            "pace": None if pace is None else round(pace, 2), "criteria": criteria}


def scorecard(rows: list[dict], names: dict, pay_on: str, pool: float = 20000.0) -> list[dict]:
    team = [k for k in names if k != "you"]
    points = {}
    for k in team:
        mine = [r for r in rows if r["owner"] == k]
        if pay_on == "go_lives":
            points[k] = sum(1.0 for r in mine if r["live"])
        else:
            points[k] = sum(1.0 for r in mine if r["live"] and r["status"] == "good")
            points[k] += sum(1.0 for r in mine if r["stage"] == "Converted")
    total = sum(points.values())
    out = [{"ads": names[k], "points": points[k], "bonus": round(pool * points[k] / total) if total else 0,
            "accounts": [r["name"] for r in rows if r["owner"] == k]} for k in team]
    return sorted(out, key=lambda r: (-r["points"], r["ads"]))


def capacity(rows: list[dict], names: dict, new_rollouts: int) -> dict:
    def hours(r):
        return HOURS["converted" if r["stage"] == "Converted" else "pilot" if r["live"] else "onboarding"]

    load = {k: sum(hours(r) for r in rows if r["owner"] == k) for k in names}
    team_hours = ADS_HOURS * (len(names) - 1)
    needed = sum(v for k, v in load.items() if k != "you") + new_rollouts * NEW_PRODUCT_HOURS
    over = max(0, needed - team_hours)
    return {"people": [{"name": names[k], "hours": load[k]} for k in names], "team_hours": team_hours,
            "needed_hours": needed, "hires": -(-over // ADS_HOURS)}
