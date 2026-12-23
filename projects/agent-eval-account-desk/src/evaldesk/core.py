"""Account health, eval runs and the QBR draft. Health signals are plain SQL, shown to the user as written."""

from datetime import date

from . import evals
from .data import TODAY

SQL = {
    "trace_change": """SELECT ROUND(100.0 * SUM(CASE WHEN week >= 5 THEN traces ELSE 0 END)
  / SUM(CASE WHEN week <= 2 THEN traces ELSE 0 END) - 100) FROM usage WHERE account_id = ?""",
    "eval_coverage": """SELECT ROUND(100.0 * SUM(evaluated) / SUM(traces))
FROM usage WHERE account_id = ? AND week >= 5""",
    "teams_active": "SELECT COUNT(*) FROM teams WHERE account_id = ? AND eval_runs_30d >= 5",
    "days_since_qbr": f"""SELECT CAST(julianday('{TODAY}') - julianday(MAX(held_on)) AS INTEGER)
FROM meetings WHERE account_id = ? AND kind = 'QBR'""",
}


def account_rows(db):
    return db.execute("SELECT * FROM accounts").fetchall()


def signals(db, account) -> list[dict]:
    value = {k: db.execute(q, (account["id"],)).fetchone()[0] for k, q in SQL.items()}
    days_left = (date.fromisoformat(account["renewal_date"]) - date.fromisoformat(TODAY)).days
    change, coverage, teams, qbr = (value[k] for k in SQL)
    rows = [
        ("trace_change", "Trace volume, last 2 weeks against first 2", f"{change:+.0f}%", change <= -20, 30),
        ("eval_coverage", "Traces that get an evaluation", f"{coverage:.0f}%", coverage < 30, 25),
        ("teams_active", "Teams running evals (5 or more in 30 days)", str(teams), teams < 2, 20),
        ("days_since_qbr", "Days since the last QBR", str(qbr), qbr > 90, 15),
    ]
    out = [{"key": k, "label": label, "value": v, "bad": bad, "points": p if bad else 0, "sql": SQL[k]}
           for k, label, v, bad, p in rows]
    out.append({"key": "renewal", "label": "Days to renewal", "value": str(days_left), "bad": days_left <= 90,
                "points": 10 if days_left <= 90 else 0, "sql": "renewal_date - today"})
    return out


def summary(db, account) -> dict:
    sig = signals(db, account)
    risk = sum(s["points"] for s in sig)
    worst = [s for s in sig if s["bad"]]
    return {
        "id": account["id"], "name": account["name"], "industry": account["industry"],
        "annual_value": account["annual_value"], "renewal_date": account["renewal_date"], "risk": risk,
        "band": "At risk" if risk >= 60 else "Watch" if risk >= 30 else "Healthy",
        "why": worst[0]["label"] + ": " + worst[0]["value"] if worst else "All signals in range",
    }


def portfolio(db) -> list[dict]:
    return sorted((summary(db, a) for a in account_rows(db)), key=lambda s: (-s["risk"], s["renewal_date"]))


def run_eval(db, account, version: str) -> dict:
    label, check = evals.CHECKS[account["check_key"]]
    traces = db.execute("SELECT * FROM traces WHERE account_id = ? AND version = ? ORDER BY id",
                        (account["id"], version)).fetchall()
    results = []
    for t in traces:
        passed, reason = check(t)
        results.append({"id": t["id"], "question": t["question"], "context": t["context"], "answer": t["answer"],
                        "tool_called": t["tool_called"], "latency_ms": t["latency_ms"], "passed": passed,
                        "reason": reason})
    return {"version": version, "check": label, "passed": sum(r["passed"] for r in results), "total": len(results),
            "results": results}


def compare(db, account) -> dict:
    before, after = run_eval(db, account, "v1"), run_eval(db, account, "v2")
    old = {r["id"].rsplit("-", 1)[0]: r["passed"] for r in before["results"]}
    broke = [r["id"] for r in after["results"] if old[r["id"].rsplit("-", 1)[0]] and not r["passed"]]
    db.execute("INSERT OR REPLACE INTO fixes VALUES (?,?,?,?,?)",
               (account["id"], account["check_key"], before["passed"], after["passed"], after["total"]))
    db.commit()
    return {"before": before, "after": after, "newly_failing": broke}


def qbr(db, account) -> dict:
    s, sig = summary(db, account), {x["key"]: x for x in signals(db, account)}
    fix = db.execute("SELECT * FROM fixes WHERE account_id = ?", (account["id"],)).fetchone()
    teams = db.execute("SELECT * FROM teams WHERE account_id = ? ORDER BY eval_runs_30d DESC", (account["id"],)).fetchall()
    idle = [t["name"] for t in teams if not t["onboarded"]]
    champion = account["champion"]
    proof = (f"On a {fix['total']}-trace test set, '{evals.CHECKS[fix['check_key']][0].lower()}' went from "
             f"{fix['before_pass']} to {fix['after_pass']} passing with the new prompt.") if fix else (
             "No proven fix yet. Run the before and after evaluation first, so this review opens with evidence.")
    plan = []
    if fix and fix["after_pass"] < fix["total"]:
        plan.append(f"Close the remaining {fix['total'] - fix['after_pass']} failing trace(s) with the AI team.")
    if fix:
        plan.append("Turn this check into an online evaluator with an alert, so the fix stays fixed in production.")
    if sig["eval_coverage"]["bad"]:
        plan.append("Restore evaluation coverage: sample live traces into scheduled eval runs.")
    if idle:
        plan.append(f"Run an onboarding workshop for {idle[0]}, the next team to bring on.")
    plan.append(f"Ask the {champion} to sponsor renewal on {account['renewal_date']}."
                if sig["renewal"]["bad"] else f"Agree one expansion goal with the {champion} for next quarter.")
    return {
        "title": f"Quarterly business review: {account['name']}",
        "goal": account["goal"],
        "health": f"{s['band']} (risk {s['risk']} of 100)",
        "usage": [f"{x['label']}: {x['value']}" for x in sig.values()],
        "evidence": proof,
        "ready": bool(fix),
        "plan": plan,
    }


