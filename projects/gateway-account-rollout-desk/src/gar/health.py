"""Account health: named, weighted signals from usage, teams, tickets and config findings."""

from __future__ import annotations

import math
import re

THRESHOLDS = {"watch": 25, "at_risk": 50}

RULES = {
    "feature_gap": r"would like|is there a way|support for|feature request|can we get",
    "rate_limit": r"\b429\b|rate.?limit|too many requests|\brpm\b|\btpm\b",
    "budget": r"budget|spend limit|over (?:the )?limit",
    "auth_key": r"\b401\b|unauthori[sz]ed|invalid (?:api )?key|authentication",
    "latency_timeout": r"time[sd]? ?out|latency|slow",
    "provider_outage": r"\b50[234]\b|upstream|outage|provider (?:is )?down",
}
ERRNAME = {"e429": "429 rate limit", "e5xx": "5xx provider", "eauth": "401 key"}
CATEGORIES = [*RULES, "other"]
CAUSE = {  # ticket theme -> the config finding that usually explains it
    "rate_limit": ["shared_limits", "team_limits"], "budget": ["budget_exhausted", "team_budgets"], "auth_key": ["provider_keys_env", "master_key_env"],
    "latency_timeout": ["retries_timeout"], "provider_outage": ["fallbacks"], "feature_gap": [],
}


def classify_rules(text: str) -> str:
    t = text.lower()
    return next((c for c, rx in RULES.items() if re.search(rx, t)), "other")


def _window(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    return rows[: len(rows) // 2], rows[len(rows) // 2:]


def usage_stats(rows: list[dict]) -> dict:
    prev, last = _window(rows)
    pr, lr = sum(r["requests"] for r in prev), sum(r["requests"] for r in last)
    errs = {k: sum(r.get(k, 0) for r in last) for k in ("e429", "e5xx", "eauth")}
    te = sum(errs.values())
    dom = max(errs, key=errs.get) if te else ""
    return {"prev_requests": pr, "last_requests": lr, "change_pct": round(100 * (lr - pr) / pr) if pr else 0,
            "error_rate_pct": round(100 * te / lr, 1) if lr else 0.0, "errors": errs, "dominant_error": dom,
            "spend_usd": round(math.fsum(r["spend"] for r in last), 2)}


def corroborated(usage: dict, teams: dict) -> list[str]:
    """Themes the account's own telemetry supports; a model may only choose among these."""
    n = max(usage["last_requests"], 1)
    out = []
    if usage["errors"]["e429"] / n >= 0.01:
        out.append("rate_limit")
    if teams["over_budget"]:
        out.append("budget")
    if usage["errors"]["e5xx"] / n >= 0.02:
        out.append("provider_outage")
    if usage["errors"]["eauth"] / n >= 0.005:
        out.append("auth_key")
    return [*out, "feature_gap", "other"]


def team_stats(teams: list[dict]) -> dict:
    over = [t["name"] for t in teams if t.get("max_budget") and t.get("spend", 0) >= t["max_budget"]]
    near = [t["name"] for t in teams if t.get("max_budget") and 0.9 * t["max_budget"] <= t.get("spend", 0) < t["max_budget"]]
    unb = [t["name"] for t in teams if not t.get("max_budget")]
    return {"over_budget": over, "near_budget": near, "unbudgeted": unb}


def signals(account: dict, usage: dict, teams: dict, blockers: list[str], warns: list[str], tickets: list[dict]) -> list[dict]:
    s: list[dict] = []

    def add(name: str, w: int, ev: str) -> None:
        s.append({"name": name, "weight": w, "evidence": ev})

    c = usage["change_pct"]
    if c <= -30:
        add("usage_drop", 25, f"requests {c}% week over week ({usage['prev_requests']} to {usage['last_requests']})")
    elif c <= -15:
        add("usage_drop", 10, f"requests {c}% week over week")
    er = usage["error_rate_pct"]
    if er >= 5:
        add("error_rate", 25, f"{er}% of requests failed last week, mostly {ERRNAME.get(usage['dominant_error'], '')} errors")
    elif er >= 2:
        add("error_rate", 10, f"{er}% of requests failed last week, mostly {ERRNAME.get(usage['dominant_error'], '')} errors")
    if teams["over_budget"]:
        add("budget_exhausted", 20, f"over budget: {', '.join(teams['over_budget'])}")
    elif teams["near_budget"]:
        add("budget_exhausted", 10, f"within 10% of budget: {', '.join(teams['near_budget'])}")
    if teams["unbudgeted"]:
        add("no_spend_ceiling", 15, f"no budget on: {', '.join(teams['unbudgeted'])}")
    tot, act = account.get("teams_total", 0), account.get("teams_active", 0)
    if tot and act / tot < 0.5:
        add("low_adoption", 15, f"{act} of {tot} teams sent traffic")
    if blockers:
        add("config_blockers", min(20, 10 * len(blockers)), f"blocking config findings: {', '.join(blockers)}")
    if warns:
        add("config_gaps", min(15, 5 * len(warns)), f"{len(warns)} non-blocking config gaps: {', '.join(warns)}")
    open_t = [t for t in tickets if t["status"] == "open"]
    if open_t and max(t["open_hours"] for t in open_t) >= 48:
        add("slow_ticket", 10, f"oldest open ticket is {max(t['open_hours'] for t in open_t)} hours old")
    base = sum(x["weight"] for x in s)
    if account.get("renewal_days", 999) <= 60 and base >= 20:
        add("renewal_soon", 15, f"renewal in {account['renewal_days']} days")
    return s


def tier(score: int) -> str:
    return "at_risk" if score >= THRESHOLDS["at_risk"] else "watch" if score >= THRESHOLDS["watch"] else "healthy"


def root_causes(themes: dict[str, list[str]], failed: set[str]) -> list[dict]:
    out = []
    for theme, tids in themes.items():
        linked = [f for f in CAUSE.get(theme, []) if f in failed]
        if theme == "feature_gap":
            out.append({"theme": theme, "tickets": tids, "finding": "", "note": "product gap: goes to the roadmap list, not a config fix"})
        elif linked:
            out.append({"theme": theme, "tickets": tids, "finding": linked[0], "note": f"explained by failed check {linked[0]}: fix the config, do not raise the limit"})
        elif theme != "other":
            out.append({"theme": theme, "tickets": tids, "finding": "", "note": "no failed config check explains it: needs a look at provider logs"})
    return out
