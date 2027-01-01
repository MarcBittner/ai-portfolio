"""Copilot Credits from what the runs really used. An estimate from public rates."""

RATES = {"answers": 2, "tools": 5, "steps": 13 / 100}
DOLLARS_PER_CREDIT = 0.01


def estimate(usage, conversations=3000):
    totals = {key: sum(u[key] for u in usage) for key in RATES}
    used = sum(totals[key] * rate for key, rate in RATES.items())
    credits = round(used / len(usage) * conversations)
    return {"credits": credits, "dollars": round(credits * DOLLARS_PER_CREDIT, 2), "conversations": conversations,
            "sum": {**totals, "runs": len(usage), "credits_in_runs": round(used, 2)}}
