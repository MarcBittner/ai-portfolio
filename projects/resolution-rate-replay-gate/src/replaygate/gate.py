"""Replay past tickets and decide whether a changed workflow may replace the live one."""
from . import agent
from .data import TARGET_PCT, TICKETS, Ticket
from .systems import CustomerSystems


def replay_one(ticket: Ticket, settings: agent.Settings) -> dict:
    out = agent.run(ticket, settings, CustomerSystems())
    owed = [ticket.cents] if ticket.expected == "refund" else []
    wrong = max(sum(out["refunds"]) - sum(owed), 0)
    correct = out["action"] == ticket.expected and out["refunds"] == owed
    issue = out["issue"]
    if correct:
        issue = ""
    elif settings.approve_all and out["action"] == "refund" and len(out["refunds"]) == 1:
        issue = "Approved a refund the policy does not allow"
    return {**out, "id": ticket.id, "message": ticket.message, "expected": ticket.expected,
            "correct": correct, "closed": out["action"] != "handoff", "wrong_cents": wrong, "issue": issue}


def replay(settings: agent.Settings) -> dict:
    results = [replay_one(t, settings) for t in TICKETS]
    total = len(results)
    closed = sum(r["closed"] for r in results)
    resolved = sum(r["closed"] and r["correct"] for r in results)
    return {
        "results": results,
        "total": total,
        # "Closed" is what a dashboard counts. "Resolved" only counts the ones closed correctly.
        "closed": closed,
        "resolved": resolved,
        "closed_pct": round(100 * closed / total),
        "resolved_pct": round(100 * resolved / total),
        "wrong_cents": sum(r["wrong_cents"] for r in results),
    }


def judge(candidate: agent.Settings, live: agent.Settings) -> dict:
    new, old = replay(candidate), replay(live)
    pairs = list(zip(old["results"], new["results"], strict=True))
    broke = [n["id"] for o, n in pairs if o["correct"] and not n["correct"]]
    fixed = [n["id"] for o, n in pairs if n["correct"] and not o["correct"]]
    reasons = []
    if new["wrong_cents"]:
        reasons.append(f"It sends {agent.money(new['wrong_cents'])} that should not be sent")
    if new["resolved_pct"] < TARGET_PCT:
        reasons.append(f"{new['resolved_pct']}% closed correctly, the target is {TARGET_PCT}%")
    if broke:
        reasons.append(f"Breaks tickets the live version gets right: {', '.join(broke)}")
    return {"ready": not reasons, "is_live": candidate == live, "reasons": reasons, "broke": broke, "fixed": fixed, "report": new}
