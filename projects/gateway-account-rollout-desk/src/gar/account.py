from __future__ import annotations

from . import checks, health, llm
from .samples import ACCOUNTS, CONFIGS, META, TICKETS, usage

MODEL_TICKET_CAP = 2


def classify_tickets(tickets: list[dict], use_model: bool, allowed: list[str], visitor: str = "") -> tuple[list[dict], list[dict]]:
    out, notes, used = [], [], 0
    for t in tickets:
        cat, src, quote = health.classify_rules(t["text"]), "rules", ""
        if cat == "other" and use_model and used < MODEL_TICKET_CAP:
            used += 1
            d, r = llm.classify_ticket(t["text"], allowed, visitor)
            notes.append({"ticket": t["id"], "label": r.label, "tier": r.tier})
            if d and d["category"] != "other":
                cat, src, quote = d["category"], "model", d["quote"]
        out.append({**t, "category": cat, "source": src, "quote": quote})
    return out, notes


def checklist(findings: list[dict]) -> list[dict]:
    order = {"blocker": 0, "warn": 1}
    bad = sorted((f for f in findings if not f["ok"]), key=lambda f: order[f["severity"]])
    return [{"step": i, "id": f["id"], "title": f["title"], "severity": f["severity"], "evidence": f["evidence"], "snippet": f["fix"]}
            for i, f in enumerate(bad, 1)]


def review(account_id: str, config: str | None = None, use_model: bool = True, visitor: str = "") -> dict:
    text = config if config is not None else CONFIGS[account_id]
    res = checks.check_config(text)
    if res["error"]:
        return {"error": res["error"]}
    v = checks.verdict(res["findings"])
    cfg = res["cfg"]
    acct = cfg.get("account") or {}
    u = health.usage_stats(usage(account_id))
    teams = health.team_stats([t for t in cfg.get("teams") or [] if isinstance(t, dict)])
    tickets, notes = classify_tickets(TICKETS[account_id], use_model, health.corroborated(u, teams), visitor)
    sig = health.signals(acct, u, teams, v["blockers"], v["warnings"], tickets)
    score = min(100, sum(s["weight"] for s in sig))
    themes: dict[str, list[str]] = {}
    for t in tickets:
        themes.setdefault(t["category"], []).append(t["id"])
    failed = {f["id"] for f in res["findings"] if not f["ok"]} | ({"budget_exhausted"} if teams["over_budget"] else set())
    steps = checklist(res["findings"])
    if teams["over_budget"]:
        steps = [{"step": 0, "id": "budget_exhausted", "title": "Team budget is used up: calls are being rejected", "severity": "blocker",
                  "evidence": f"over budget: {', '.join(teams['over_budget'])}",
                  "snippet": "POST /team/update  {\"team_id\": \"<id>\", \"max_budget\": <approved amount>}   # after finance confirms"}, *steps]
        steps = [{**x, "step": i} for i, x in enumerate(steps, 1)]
    return {"account": {"id": account_id, "name": META[account_id][0], "blurb": META[account_id][1], "renewal_days": acct.get("renewal_days")},
            "score": score, "tier": health.tier(score), "thresholds": health.THRESHOLDS, "signals": sig, "usage": u, "teams": teams,
            "config": v, "findings": res["findings"], "tickets": tickets, "model_notes": notes, "model_options": health.corroborated(u, teams),
            "root_causes": health.root_causes(themes, failed), "checklist": steps}


def update_facts(r: dict) -> dict:
    steps = r["checklist"]
    return {"team": r["account"]["name"], "tier": r["tier"], "score": r["score"], "fix_first": [s["id"] for s in steps[:3]],
            "follow_up_days": 7 if r["tier"] == "at_risk" else 14}


def portfolio() -> list[dict]:
    rows = []
    for a in ACCOUNTS:
        r = review(a["id"], use_model=False)
        rows.append({**a, "score": r["score"], "tier": r["tier"], "renewal_days": r["account"]["renewal_days"],
                     "top_signal": max(r["signals"], key=lambda s: s["weight"])["name"] if r["signals"] else "none",
                     "blockers": r["config"]["blockers"]})
    return sorted(rows, key=lambda x: -x["score"])


def roadmap() -> dict:
    n = len(ACCOUNTS)
    counts: dict[str, list[str]] = {}
    asks = []
    for a in ACCOUNTS:
        r = review(a["id"], use_model=False)
        for f in r["findings"]:
            if not f["ok"]:
                counts.setdefault(f["id"], []).append(a["name"])
        asks += [{"account": a["name"], "ticket": t["id"], "text": t["text"]} for t in r["tickets"] if t["category"] == "feature_gap"]
    titles = {f["id"]: f["title"] for f in checks.check_config(CONFIGS["harbor-retail"])["findings"]}
    gaps = [{"id": k, "title": titles[k], "accounts": v, "count": len(v), "of": n,
             "proposal": "warn at startup" if len(v) * 3 >= n else ""} for k, v in counts.items()]
    return {"recurring": sorted(gaps, key=lambda g: -g["count"]), "feature_asks": asks}
