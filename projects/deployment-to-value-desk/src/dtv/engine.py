"""Plan schedule, delivery health, value forecast and the go decision. All deterministic."""
from . import program as p


def schedule(choices: dict[str, str]) -> list[dict]:
    delay = {}
    for b in p.BLOCKERS:
        opt = next((o for o in b["options"] if o["id"] == choices.get(b["id"])), None)
        delay[b["milestone"]] = delay.get(b["milestone"], 0) + (opt["delay"] if opt else b["delay"])
    rows, by_id = [], {}
    for mid, name, team, owner, weeks, after, needs, measure, done in p.MILESTONES:
        start = max((by_id[d]["end"] for d in after), default=0)
        row = {"id": mid, "name": name, "team": team, "owner": owner, "after": after, "needs": needs,
               "measure": measure, "done": done, "delay": delay.get(mid, 0), "start": start,
               "end": start + weeks + delay.get(mid, 0), "critical": False}
        rows.append(row)
        by_id[mid] = row
    stack = ["launch"]
    while stack:
        row = by_id[stack.pop()]
        row["critical"] = True
        stack += [d for d in row["after"] if by_id[d]["end"] == row["start"]]
    for row in rows:
        row["status"] = ("done" if row["done"] else "blocked" if _open_blocker(row["id"], choices)
                         else "in progress" if row["start"] < p.NOW_WEEK else "not started")
    return rows


def _open_blocker(mid: str, choices: dict[str, str]) -> bool:
    return any(b["milestone"] == mid and not _chosen(b, choices) for b in p.BLOCKERS)


def _chosen(blocker: dict, choices: dict[str, str]) -> dict | None:
    return next((o for o in blocker["options"] if o["id"] == choices.get(blocker["id"])), None)


def use_cap(choices: dict[str, str]) -> float:
    cap = 1.0
    for b in p.BLOCKERS:
        opt = _chosen(b, choices)
        cap *= opt["cap"] if opt else 1.0
    return cap


def first_year_spend(launch_week: int, cap: float) -> int:
    total = 0.0
    for week in range(launch_week + 1, p.YEAR_WEEKS + 1):
        total += p.WEEKLY_SPEND_AT_FULL_USE * cap * min(1.0, (week - launch_week) / p.RAMP_WEEKS)
    return int(round(total, -3))


def pilot(met: set[str]) -> list[dict]:
    weeks = p.PILOT + ([p.PILOT_NEXT] if "pilot-week" in met else [])
    return [{"week": i, "active": a, "users": p.PILOT_USERS, "percent": round(100 * a / p.PILOT_USERS),
             "minutes": m, "saved": round(p.BASELINE_MINUTES - m, 1)} for i, (a, m) in enumerate(weeks, 1)]


def gates(met: set[str]) -> list[dict]:
    last = pilot(met)[-1]
    out = []
    for gid, kind, text, owner, evidence, ready in p.GATES:
        if gid == "adoption":
            evidence = f"Pilot week {last['week']}: {last['active']} of {last['users']} active ({last['percent']}%)"
            ready = last["percent"] >= 80
        out.append({"id": gid, "kind": kind, "text": text, "owner": owner, "evidence": evidence,
                    "met": ready or (gid != "adoption" and gid in met), "recorded": gid != "adoption" and gid in met and not ready,
                    "can_record": gid != "adoption"})
    return out


def view(choices: dict[str, str], met: set[str]) -> dict:
    rows = schedule(choices)
    launch = rows[-1]["end"]
    late = max(0, launch - p.COMMITTED_LAUNCH)
    gate_rows = gates(met)
    open_blockers = [b for b in p.BLOCKERS if not _chosen(b, choices)]
    unmet = [g for g in gate_rows if not g["met"]]
    deductions = []
    if late:
        deductions.append({"points": min(40, 8 * late), "why": f"Launch forecast is {late} week{'s' if late > 1 else ''} past week {p.COMMITTED_LAUNCH}"})
    deductions += [{"points": 10, "why": f"No decision yet: {b['title']}"} for b in open_blockers]
    deductions += [{"points": 4, "why": f"Gate not met: {g['text']}"} for g in unmet]
    confidence = max(0, 100 - sum(d["points"] for d in deductions))
    cap = use_cap(choices)
    spend = first_year_spend(launch, cap)
    baseline = first_year_spend(p.COMMITTED_LAUNCH, 1.0)
    reasons = []
    if late:
        reasons.append(f"Forecast launch is week {launch}, committed week is {p.COMMITTED_LAUNCH}.")
    reasons += [f"Open blocker: {b['title']}." for b in open_blockers]
    reasons += [f"Gate not met: {g['text']}." for g in unmet]
    return {
        "program": p.NAME, "now_week": p.NOW_WEEK, "committed_week": p.COMMITTED_LAUNCH, "launch_week": launch,
        "weeks_late": late, "confidence": confidence, "deductions": deductions, "milestones": rows,
        "blockers": [{**b, "chosen": choices.get(b["id"]) if _chosen(b, choices) else None} for b in p.BLOCKERS],
        "gates": gate_rows, "go": not reasons, "go_reasons": reasons,
        "value": {"use_cap_percent": round(cap * 100), "first_year_spend": spend, "committed_spend": baseline,
                  "spend_gap": baseline - spend, "pilot": pilot(met), "next_week_available": "pilot-week" not in met, "baseline_minutes": p.BASELINE_MINUTES,
                  "target_minutes": p.TARGET_MINUTES},
    }
