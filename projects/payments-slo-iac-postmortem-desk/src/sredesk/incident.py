from __future__ import annotations

import re

from . import slo

BLAME = [
    (r"\bhuman error\b", "names a person's mistake as the cause; ask what let the change through"),
    (r"\b(careless|sloppy|negligent|incompetent|lazy)\b", "judges a person; describe the conditions instead"),
    (r"\b(should have|failed to|forgot to|didn'?t bother)\b", "assumes the right action was obvious at the time"),
    (r"\b(his|her|their) (mistake|fault)\b", "assigns fault to a person"),
    (r"\bblame\b", "the word itself usually signals fault-finding"),
]
NAME = re.compile(r"\b(?:[A-Z][a-z]+) (?:pushed|deployed|merged|changed|ran|approved|edited)\b")

INCIDENTS = {
    "bad-deploy": {
        "title": "Card authorizations timing out after a release",
        "service": "card-authorization",
        "events": [
            ("T-00:12", "release", "Release 412 rolls to 100% of card-authorization; issuer-gateway timeout default drops from 2000 ms to 400 ms."),
            ("T+00:00", "impact", "Authorization success starts falling; p99 latency passes the 800 ms SLI threshold."),
            ("T+00:04", "alert", "Burn-rate page fires: {short}x over 1 h, {long}x over 6 h."),
            ("T+00:09", "ack", "On-call acknowledges and opens the incident channel."),
            ("T+00:21", "mitigate", "Traffic shifted back to revision 411."),
            ("T+00:34", "recover", "Authorization success back above target for 3 consecutive minutes."),
        ],
        "factors": [
            "The timeout default was changed in a shared client library and the change looked cosmetic in review.",
            "The release pipeline had no canary stage for services whose SLO target is 99.95%.",
            "Staging issuer-gateway responds in 90 ms, so the shorter timeout never failed there.",
        ],
        "went_well": ["The page fired within 4 minutes because the alert is tied to burn rate, not a static error count.", "Rollback to the previous revision was one command."],
        "actions": [
            {"action": "Add a 10% canary stage that aborts when the 1 h burn rate exceeds 6x", "owner_role": "platform", "automation": True, "prevents": "Same class of config change reaching 100% of traffic"},
            {"action": "Run a synthetic issuer-gateway check with production-like latency in staging", "owner_role": "payments", "automation": True, "prevents": "Timeouts that only fail under production latency"},
            {"action": "Require an SLO-impact note on changes to shared client defaults", "owner_role": "payments", "automation": False, "prevents": "Defaults changing without a reviewer asking about the SLO"},
        ],
    },
    "connection-exhaustion": {
        "title": "Virtual card creation slow during month-end batch",
        "service": "virtual-card-issuing",
        "events": [
            ("T-02:00", "load", "Month-end expense batch starts; card-create calls double."),
            ("T+00:00", "impact", "Connection pool to the database reaches its limit; card-create calls queue and 1.2% return 503."),
            ("T+00:50", "alert", "Ticket alert fires: {t72}x over 72 h and {long}x over 6 h. The page threshold is 14.4x, so nobody is woken."),
            ("T+03:10", "ack", "Ticket picked up by the next business-hours shift."),
            ("T+10:40", "mitigate", "Pool size raised and batch concurrency capped."),
            ("T+11:00", "recover", "Error rate back to baseline."),
        ],
        "factors": [
            "A slow burn stayed under the page threshold, so it waited for business hours.",
            "The pool limit was set in code once and never revisited as batch volume grew.",
            "The batch job and the live API share one connection pool.",
        ],
        "went_well": ["The ticket alert caught a slow burn the page alert was designed to ignore."],
        "actions": [
            {"action": "Add a 6 h / 6x page tier so sustained slow burns on payment paths wake someone", "owner_role": "sre", "automation": True, "prevents": "Slow burns waiting hours for a human"},
            {"action": "Give the batch job its own pool and an enforced concurrency cap", "owner_role": "platform", "automation": True, "prevents": "Batch load starving live traffic"},
            {"action": "Alert at 70% pool utilisation, ahead of exhaustion", "owner_role": "sre", "automation": True, "prevents": "Pool exhaustion arriving without warning"},
        ],
    },
}


def draft(scenario: str) -> dict:
    inc = INCIDENTS[scenario]
    rep = next(s for s in slo.report(scenario)["services"] if s["service"] == inc["service"])
    sc = slo.SCENARIOS[scenario]
    consumed = round(100 * (slo.report("quiet")["services"][[s for s in slo.SERVICES].index(inc["service"])]["budget_remaining_pct"] - rep["budget_remaining_pct"]) / 100, 1)
    a = {x["severity"]: x for x in rep["alerts"]}
    fmt = {"short": a["page"]["burn_short"] if scenario == "bad-deploy" else a["page"]["burn_long"], "long": a["page"]["burn_long"], "t72": a["ticket"]["burn_long"]}
    events = [(t, k, x.format(**fmt)) for t, k, x in inc["events"]]
    return {
        "scenario": scenario, "title": inc["title"], "service": inc["service"], "blameless_check": blameless(render_text(inc)),
        "impact": {"elevated_error_hours": sc["hours"], "budget_consumed_pct_of_month": consumed, "budget_remaining_pct": rep["budget_remaining_pct"], "bad_events": rep["bad_events"]},
        "timeline": [{"t": t, "kind": k, "text": x} for t, k, x in events],
        "contributing_factors": inc["factors"], "went_well": inc["went_well"], "actions": inc["actions"],
        "automation_share": f'{sum(a["automation"] for a in inc["actions"])} of {len(inc["actions"])}',
    }


def render_text(inc: dict) -> str:
    return " ".join([inc["title"]] + [e[2] for e in inc["events"]] + inc["factors"] + inc["went_well"] + [a["action"] for a in inc["actions"]])


def blameless(text: str) -> dict:
    findings = []
    for pat, why in BLAME:
        for m in re.finditer(pat, text, re.I):
            findings.append({"phrase": m.group(0), "why": why})
    for m in NAME.finditer(text):
        findings.append({"phrase": m.group(0), "why": "puts a person in the subject of a cause; name the role, the system or the step"})
    return {"clean": not findings, "findings": findings}
