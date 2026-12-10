"""Every tenant accounted for: owner, state, cloud and AI spend against budget, version, and a way out."""

from __future__ import annotations

import calendar
import math

CURRENT_AKS = "1.33"
DAY, MONTH_DAYS = 10, calendar.monthrange(2026, 12)[1]
TOKEN_PRICE_PER_M = 6.0

# name, owner, state, cloud budget, cloud spend to date, token budget (M), tokens to date (M), AKS, idle days
SEED = (
    ("scheduling-prod", "r.alvarez@example.com", "active", 9000, 2710, 30, 8.1, "1.33", 0),
    ("credentialing-prod", "m.chen@example.com", "active", 6000, 3050, 20, 4.0, "1.31", 0),
    ("matching-dev", "s.okafor@example.com", "active", 2000, 540, 10, 9.4, "1.33", 1),
    ("payroll-test", "j.novak@example.com", "active", 1500, 310, 2, 0.1, "1.31", 4),
    ("chatbot-pilot-dev", "", "active", 1200, 405, 15, 0.0, "1.30", 63),
    ("reporting-dev", "a.singh@example.com", "active", 800, 190, 1, 0.0, "1.32", 41),
)
KEYS = ("name", "owner", "state", "cloud_budget", "cloud_spend", "token_budget", "tokens", "aks", "idle_days")


def seed() -> list[dict]:
    return [dict(zip(KEYS, row, strict=True)) for row in SEED]


def view(tenant: dict) -> dict:
    run_rate = MONTH_DAYS / DAY
    cloud = tenant["cloud_spend"] * run_rate
    ai = tenant["tokens"] * run_rate * TOKEN_PRICE_PER_M
    token_pct = tenant["tokens"] * run_rate / tenant["token_budget"] if tenant["token_budget"] else 0
    flags = []
    if not tenant["owner"]:
        flags.append("no owner")
    if cloud > tenant["cloud_budget"]:
        flags.append("cloud forecast over budget")
    if token_pct > 1:
        flags.append("token forecast over budget")
    if tenant["aks"] < "1.32":
        flags.append(f"AKS {tenant['aks']} is past the deadline")
    if tenant["idle_days"] >= 30:
        flags.append(f"idle {tenant['idle_days']} days")
    if tenant["state"] == "retired":
        cloud, ai, flags = tenant["cloud_spend"], tenant["tokens"] * TOKEN_PRICE_PER_M, []
    return {**tenant, "cloud_forecast": round(cloud), "ai_forecast": round(ai), "flags": flags}


def report(tenants: list[dict]) -> dict:
    rows = [view(t) for t in tenants]
    live = [r for r in rows if r["state"] != "retired"]
    return {
        "tenants": rows,
        "totals": {
            "live": len(live),
            "owned": sum(1 for r in live if r["owner"]),
            "current_version": sum(1 for r in live if r["aks"] == CURRENT_AKS),
            "cloud_forecast": round(math.fsum(r["cloud_forecast"] for r in live)),
            "cloud_budget": sum(r["cloud_budget"] for r in live),
            "ai_forecast": round(math.fsum(r["ai_forecast"] for r in live)),
        },
    }


def retire_steps(name: str) -> list[str]:
    return [
        f"Export {name} logs and cost history to the audit archive",
        f"Revoke the identity groups and role assignments for {name}",
        "Close the AI gateway workspace and its keys",
        "Delete the namespace and landing zone (30-day soft delete)",
        "Archive the repository",
    ]
