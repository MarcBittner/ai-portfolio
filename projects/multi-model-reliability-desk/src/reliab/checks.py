"""Plain functions over the document. A finding is `config` when a change to the document fixes it, `action` when an operator must act."""

from __future__ import annotations

import math

from .model import BUDGET_LOW_PCT, NOISY_SHARE, PAGE_1H, PAGE_6H, TICKET_24H


def budget(d: dict) -> dict:
    t, slo = d["traffic"], d["slo"]
    rph, errs = t["requests_per_hour"], t["errors"]
    allowed = 1 - slo["target"] / 100

    def burn(h: int) -> float:
        return round(sum(errs[-h:]) / (rph * min(h, len(errs))) / allowed, 2)

    total_budget = rph * 24 * slo["window_days"] * allowed
    used_now = sum(errs) / total_budget * 100
    used = round(t["budget_used_before_pct"] + used_now, 1)
    b6 = burn(6)
    per_day_pct = b6 * 100 / slo["window_days"]
    days = round((100 - used) / per_day_pct, 1) if per_day_pct > 0 and used < 100 else (0.0 if used >= 100 else 99.9)
    return {"burn_1h": burn(1), "burn_6h": burn(6), "burn_24h": burn(min(24, len(errs))), "used_pct": used, "days_left": days}


def chain(d: dict) -> dict:
    fams: dict[str, float] = {}
    for p in d["providers"]:
        fams[p["family"]] = max(fams.get(p["family"], 0), p["availability"])
    fail = math.prod(1 - a / 100 for a in fams.values())
    start, attempts = 0.0, []
    for p in d["providers"]:
        end = start + p["p95_ms"]
        attempts.append({"name": p["name"], "starts_ms": round(start), "ends_ms": round(end), "fits": end <= d["deadline_ms"]})
        start += p["timeout_ms"]
    return {"effective_pct": round((1 - fail) * 100, 3), "attempts": attempts, "families": len(fams)}


def _f(code: str, kind: str, title: str, evidence: str, fix: str, patch: list[tuple[str, object]] | None = None) -> dict:
    return {"code": code, "kind": kind, "title": title, "evidence": evidence, "fix": fix, "patch": patch or []}


def burn_alert(d: dict) -> list[dict]:
    b = budget(d)
    out = []
    if b["burn_1h"] >= PAGE_1H and b["burn_6h"] >= PAGE_6H:
        out.append(_f("BURN_PAGE", "action", "Fast burn: page the on-call", f"burn rate {b['burn_1h']} over 1 hour and {b['burn_6h']} over 6 hours (page at {PAGE_1H} and {PAGE_6H}); {b['used_pct']}% of the budget is used, {b['days_left']} days left at this rate",
                      "Page the on-call now and freeze risky deploys until the burn falls"))
    elif b["burn_24h"] >= TICKET_24H:
        out.append(_f("BURN_TICKET", "action", "Slow burn: open a ticket", f"burn rate {b['burn_24h']} over 24 hours (ticket at {TICKET_24H}); {b['used_pct']}% of the budget is used", "Open a ticket and find the source before the budget is gone"))
    if b["used_pct"] >= BUDGET_LOW_PCT:
        out.append(_f("BUDGET_LOW", "action", "Error budget nearly spent", f"{b['used_pct']}% of the {d['slo']['window_days']} day budget is used (the warning is at {BUDGET_LOW_PCT}%)", "Slow risky releases and spend the rest on reliability work"))
    return out


def chain_availability(d: dict) -> list[dict]:
    c, target = chain(d), d["slo"]["target"]
    if c["effective_pct"] >= target:
        return []
    need = 1 - (1 - target / 100) / (1 - c["effective_pct"] / 100)
    avail = math.ceil(round(need * 1000, 6)) / 10
    worst = max(p["p95_ms"] for p in d["providers"])
    add = {"name": "added-fallback", "family": "new-family", "availability": avail, "p95_ms": worst, "timeout_ms": math.ceil(worst * 1.5)}
    return [_f("CHAIN_AVAILABILITY", "config", "The model chain cannot reach the objective", f"{c['families']} independent provider famil{'y' if c['families'] == 1 else 'ies'} give {c['effective_pct']}% against a {target}% objective, before any traffic fails for other reasons",
               f"Add a provider from a different family with at least {avail}% availability", [("providers", [*d["providers"], add])])]


def _with_timeouts(d: dict, k: float) -> dict:
    return {**d, "providers": [{**p, "timeout_ms": min(p["timeout_ms"], math.ceil(p["p95_ms"] * k))} for p in d["providers"]]}


def chain_deadline(d: dict) -> list[dict]:
    c = chain(d)
    late = [a for a in c["attempts"] if not a["fits"]]
    if not late:
        return []
    ev = "; ".join(f"{a['name']} would finish at {a['ends_ms']} ms" for a in late)
    k = next((k for k in (1.5, 1.25, 1.1) if all(a["fits"] for a in chain(_with_timeouts(d, k))["attempts"])), 1.1)
    return [_f("CHAIN_DEADLINE", "config", "Fallbacks cannot finish inside the request deadline", f"deadline {d['deadline_ms']} ms; if earlier providers wait out their timeouts, {ev}",
               f"Cut each timeout to {k} times that provider's p95 so every fallback gets a turn", [("providers", _with_timeouts(d, k)["providers"])])]


def shared_family(d: dict) -> list[dict]:
    fams: dict[str, list[str]] = {}
    for p in d["providers"]:
        fams.setdefault(p["family"], []).append(p["name"])
    shared = {f: n for f, n in fams.items() if len(n) > 1}
    if not shared:
        return []
    ev = "; ".join(f"{', '.join(n)} share family {f}" for f, n in shared.items())
    return [_f("SHARED_FAMILY", "action", "Providers that fail together are counted once", f"{ev}; they are counted as one for availability because one outage takes them all", "Put the second provider on a different platform and region, or do not count it as a fallback")]


def orgs(d: dict) -> list[dict]:
    out = []
    cap = d.get("capacity_rpm", 0)
    for i, o in enumerate(d["orgs"]):
        lim = o.get("limit_rpm")
        if lim is None:
            fair = math.ceil(min(o["peak_rpm"] * 1.5, cap * NOISY_SHARE))
            out.append(_f("ORG_NO_LIMIT", "config", f"{o['name']} has no usage limit", f"{o['name']} peaked at {o['peak_rpm']} requests a minute against a capacity of {cap}, and nothing stops it", f"Set a limit of {fair} requests a minute", [(f"orgs.{i}.limit_rpm", fair)]))
        elif o["peak_rpm"] > lim:
            out.append(_f("ORG_OVER_LIMIT", "action", f"{o['name']} exceeded its limit", f"{o['name']} peaked at {o['peak_rpm']} requests a minute against a limit of {lim}; requests above it get a 429 with a retry time", "Keep the limit; tell the customer and offer a higher plan"))
        if cap and o["peak_rpm"] > cap * NOISY_SHARE:
            out.append(_f("ORG_NOISY", "action", f"{o['name']} takes a large share of capacity", f"{o['name']} peaked at {o['peak_rpm']} of {cap} requests a minute, {round(o['peak_rpm'] / cap * 100)}% (the threshold is {round(NOISY_SHARE * 100)}%)", "Move it to dedicated capacity so other organizations keep their service"))
    return out


RUN = [("BURN", burn_alert), ("CHAIN_AVAILABILITY", chain_availability), ("CHAIN_DEADLINE", chain_deadline), ("SHARED_FAMILY", shared_family), ("ORGS", orgs)]
