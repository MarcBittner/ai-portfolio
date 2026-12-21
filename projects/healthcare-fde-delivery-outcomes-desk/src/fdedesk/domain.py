from __future__ import annotations

from .data import GATES, OUTCOMES, TASKS, TEAMS


def schedule(team: str) -> dict:
    """Earliest-start schedule; returns per-task start/end, the critical path and the finish week."""
    tasks = {t[0]: t for t in TASKS[team]}
    end: dict[str, int] = {}
    via: dict[str, str | None] = {}

    def finish(tid: str) -> int:
        if tid in end:
            return end[tid]
        _, _, weeks, _, deps = tasks[tid]
        start, prev = 0, None
        for d in deps:
            f = finish(d)
            if f > start:
                start, prev = f, d
        end[tid], via[tid] = start + weeks, prev
        return end[tid]

    for tid in tasks:
        finish(tid)
    last = max(end, key=lambda k: end[k])
    path, cur = [], last
    while cur:
        path.append(cur)
        cur = via[cur]
    path.reverse()
    rows = [{"id": t, "name": tasks[t][1], "start": end[t] - tasks[t][2], "end": end[t], "critical": t in path} for t in tasks]
    return {"finish": end[last], "critical_path": path, "tasks": rows}


def peak_demand(team: str) -> int:
    sched = schedule(team)
    demand = {t[0]: t[3] for t in TASKS[team]}
    peak = 0
    for w in range(sched["finish"]):
        peak = max(peak, sum(demand[r["id"]] for r in sched["tasks"] if r["start"] <= w < r["end"]))
    return peak


def team_view(team: str, engineers: int | None = None) -> dict:
    t = TEAMS[team]
    eng = t["engineers"] if engineers is None else engineers
    peak = peak_demand(team)
    sched = schedule(team)
    # Fewer engineers than peak concurrent demand stretches the schedule proportionally;
    # each spare engineer (at most 2) pairs on the critical path and pulls it in one week.
    stretch = max(1.0, peak / eng) if eng else 99.0
    spare = max(0, min(2, eng - peak))
    forecast = round(sched["finish"] * stretch - spare, 1)
    load = round(peak / eng, 2) if eng else 9.9
    return {"team": team, "customer": t["customer"], "region": t["region"], "engineers": eng, "peak_demand": peak,
            "load": load, "go_live": t["go_live"], "forecast": forecast, "slip": round(forecast - t["go_live"], 1),
            "critical_path": sched["critical_path"], "tasks": sched["tasks"]}


def signoff(team: str, view: dict | None = None) -> list[dict]:
    t = TEAMS[team]
    v = view or team_view(team)
    return [
        {"criterion": "Data integrity: 99% of HL7/FHIR/DICOM messages pass validation", "ok": t["hl7_pass"] >= GATES["hl7_pass"],
         "detail": f"{t['hl7_pass']*100:.1f}% pass"},
        {"criterion": "Architecture review held", "ok": t["arch_review"], "detail": "done" if t["arch_review"] else "not held"},
        {"criterion": "Delivery plan finishes by the go-live week", "ok": v["slip"] <= 0,
         "detail": f"forecast week {v['forecast']} vs {t['go_live']}"},
        {"criterion": "Customer sign-off received", "ok": t["customer_signoff"], "detail": "signed" if t["customer_signoff"] else "pending"},
    ]


def outcome_view(team: str) -> dict:
    o = OUTCOMES[team]
    total = o["target"] - o["baseline"]
    done = o["current"] - o["baseline"]
    pct = round(100 * done / total) if total else 100
    risk = []
    if o["nps"] < GATES["nps_floor"]:
        risk.append(f"NPS {o['nps']} is under the {GATES['nps_floor']} floor")
    if pct < 25:
        risk.append(f"only {pct}% of the outcome target reached")
    v = team_view(team)
    if v["slip"] > 0 and risk:
        risk.append(f"delivery is {v['slip']} weeks late while the outcome lags")
    return {**o, "team": team, "customer": TEAMS[team]["customer"], "progress_pct": pct,
            "retention_risk": "high" if len(risk) >= 2 else "watch" if risk else "low", "reasons": risk}


def portfolio(allocation: dict[str, int] | None = None) -> dict:
    alloc = allocation or {k: v["engineers"] for k, v in TEAMS.items()}
    teams = [team_view(k, alloc[k]) for k in TEAMS]
    regions: dict[str, dict] = {}
    for v in teams:
        r = regions.setdefault(v["region"], {"engineers": 0, "late_weeks": 0.0})
        r["engineers"] += v["engineers"]
        r["late_weeks"] = round(r["late_weeks"] + max(0.0, v["slip"]), 1)
    return {"teams": teams, "regions": regions, "total_engineers": sum(alloc.values()),
            "total_late_weeks": round(sum(max(0.0, v["slip"]) for v in teams), 1)}


def move(frm: str, to: str, n: int = 1) -> dict:
    """Re-allocate engineers between teams; refuses moves that leave the lender over-loaded."""
    if frm not in TEAMS or to not in TEAMS or frm == to or n < 1:
        raise ValueError("choose two different teams and a positive number")
    alloc = {k: v["engineers"] for k, v in TEAMS.items()}
    alloc[frm] -= n
    alloc[to] += n
    before, after = portfolio(), portfolio(alloc)
    lender = next(v for v in after["teams"] if v["team"] == frm)
    ok = alloc[frm] >= 1 and lender["slip"] <= max(0.0, next(v for v in before["teams"] if v["team"] == frm)["slip"])
    reason = "accepted: the lender stays on schedule" if ok else (
        f"refused: {frm} would go to week {lender['forecast']} against a go-live of week {lender['go_live']}")
    return {"accepted": ok, "reason": reason, "before_late_weeks": before["total_late_weeks"],
            "after_late_weeks": after["total_late_weeks"], "after": after}


def best_move() -> dict | None:
    """Try every single-engineer move and keep the accepted one that removes the most late weeks."""
    best = None
    for a in TEAMS:
        for b in TEAMS:
            if a == b:
                continue
            try:
                r = move(a, b)
            except ValueError:
                continue
            gain = r["before_late_weeks"] - r["after_late_weeks"]
            if r["accepted"] and gain > 0 and (best is None or gain > best["gain"]):
                best = {"from": a, "to": b, "gain": round(gain, 1), **r}
    return best
