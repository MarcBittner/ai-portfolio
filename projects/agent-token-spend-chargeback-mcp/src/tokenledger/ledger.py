"""Cost, budget status, chargeback and month-end forecast. Money is rounded only at the edge."""

from collections import defaultdict
from datetime import date, timedelta

from tokenledger import data


def _cost_by(rows, key):
    out: dict = defaultdict(float)
    for r in rows:
        out[key(r)] += data.cost(r["model"], r["tokens_in"], r["tokens_out"])
    return out


def month_rows(rows):
    return [r for r in rows if r["date"] >= data.MONTH_START.isoformat()]


def budget_status(rows, teams, team):
    t = teams[team]
    spent = _cost_by(month_rows(rows), lambda r: r["team"]).get(team, 0.0)
    fc = forecast(rows, team)
    pct = spent / t["budget"] * 100
    proj = fc["projected_month_end"]
    state = "over" if spent > t["budget"] else "at-risk" if proj > t["budget"] else "ok"
    return {"team": team, "gl_code": t["gl"], "owner": t["owner"], "budget": t["budget"], "spent_to_date": round(spent, 2),
            "percent_used": round(pct, 1), "projected_month_end": proj, "state": state}


def forecast(rows, team):
    daily = _cost_by([r for r in rows if r["team"] == team], lambda r: r["date"])
    days = [data.TODAY - timedelta(days=i) for i in range(6, -1, -1)]
    last7 = [daily.get(d.isoformat(), 0.0) for d in days]
    prior = [daily.get((d - timedelta(days=7)).isoformat(), 0.0) for d in days]
    run = sum(last7) / 7
    trend = (sum(last7) / max(sum(prior), 1e-9) - 1) / 7
    spent = sum(v for k, v in daily.items() if k >= data.MONTH_START.isoformat())
    left = (data.MONTH_END - data.TODAY).days
    point = spent + run * left * (1 + max(min(trend, 0.05), -0.05) * left / 2)
    spread = (max(last7) - min(last7)) / 2 * left
    return {"team": team, "daily_run_rate": round(run, 2), "week_over_week_per_day": round(trend, 4), "days_left": left,
            "projected_month_end": round(point, 2), "low": round(point - spread, 2), "high": round(point + spread, 2),
            "method": "trailing 7-day run rate with damped trend; band is the 7-day daily range"}


def chargeback(rows, teams):
    by = _cost_by(month_rows(rows), lambda r: r["team"])
    direct = {t: by.get(t, 0.0) for t, v in teams.items() if not v["shared"]}
    shared = sum(by.get(t, 0.0) for t, v in teams.items() if v["shared"])
    total_direct = sum(direct.values()) or 1.0
    lines = []
    for t, amt in direct.items():
        alloc = shared * amt / total_direct
        lines.append({"team": t, "gl_code": teams[t]["gl"], "direct": round(amt, 2), "shared_allocation": round(alloc, 2),
                      "charge": round(amt + alloc, 2)})
    return {"period": data.MONTH_START.strftime("%Y-%m"), "as_of": data.TODAY.isoformat(), "lines": lines,
            "shared_pool": round(shared, 2), "allocation_key": "share of direct spend",
            "total": round(sum(x["charge"] for x in lines), 2), "by_model": {m: round(v, 2) for m, v in
            sorted(_cost_by(month_rows(rows), lambda r: r["model"]).items())}}


def anomalies(rows):
    out = []
    for team in {r["team"] for r in rows}:
        daily = _cost_by([r for r in rows if r["team"] == team], lambda r: r["date"])
        recent = sum(daily.get((data.TODAY - timedelta(days=i)).isoformat(), 0.0) for i in range(3)) / 3
        base = sorted(daily.get((data.TODAY - timedelta(days=i)).isoformat(), 0.0) for i in range(10, 40))
        med = base[len(base) // 2]
        if med and recent > 1.6 * med:
            out.append({"team": team, "recent_3d_avg": round(recent, 2), "baseline_median": round(med, 2),
                        "ratio": round(recent / med, 2)})
    return sorted(out, key=lambda a: -a["ratio"])


def last_day() -> date:
    return data.TODAY
