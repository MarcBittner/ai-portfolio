"""Quarter plan: capacity after measured on-call load, and what the asks add up to."""

from scorecard_desk import catalog

ENGINEERS = 5
WEEKS = 13
LEAVE_AND_HOLIDAY_WEEKS = 8
HOURS_PER_PAGE = 5
HOURS_PER_NIGHT_PAGE = 9  # includes the lost next morning
HOURS_PER_WEEK = 32

ITEMS = [
    {"id": "R1", "title": "Own and harden webhook-relay", "weeks": 8, "kind": "reliability",
     "customer": "Customers lose events and open escalations",
     "fixes": {"webhook-relay": {"owner", "runbook", "cve", "slo", "coverage", "timeouts"}}},
    {"id": "R2", "title": "SLO and CVE cleanup on invoice-worker", "weeks": 4, "kind": "reliability",
     "customer": "Late invoices at month end",
     "fixes": {"invoice-worker": {"cve", "slo", "coverage"}}},
    {"id": "F1", "title": "Usage-based pricing", "weeks": 18, "kind": "feature",
     "customer": "Two renewals ask to pay for what they use", "fixes": {}},
    {"id": "F2", "title": "Multi-currency invoices", "weeks": 14, "kind": "feature",
     "customer": "Opens sales in two regions", "fixes": {}},
    {"id": "F3", "title": "Self-serve plan changes", "weeks": 9, "kind": "feature",
     "customer": "Cuts a support queue of manual changes", "fixes": {}},
    {"id": "F4", "title": "Redesigned export screen", "weeks": 7, "kind": "feature",
     "customer": "No customer request on file", "fixes": {}},
]
BY_ID = {i["id"]: i for i in ITEMS}
PM_ASK = ["F1", "F2", "F3", "F4"]
PROPOSED = ["R1", "R2", "F1", "F3"]


def capacity() -> dict:
    pages = sum(s["pages_90d"] for s in catalog.SERVICES)
    night = sum(s["night_pages_90d"] for s in catalog.SERVICES)
    oncall = round(((pages - night) * HOURS_PER_PAGE + night * HOURS_PER_NIGHT_PAGE) / HOURS_PER_WEEK)
    raw = ENGINEERS * WEEKS
    return {"raw_weeks": raw, "leave_weeks": LEAVE_AND_HOLIDAY_WEEKS, "oncall_weeks": oncall,
            "available_weeks": raw - LEAVE_AND_HOLIDAY_WEEKS - oncall, "pages_90d": pages,
            "night_pages_90d": night}


def evaluate(selected: list[str]) -> dict:
    ids = [i["id"] for i in ITEMS if i["id"] in selected]
    cap = capacity()
    asked = sum(BY_ID[i]["weeks"] for i in ids)
    fixed: dict[str, set[str]] = {}
    for i in ids:
        for service, rules in BY_ID[i]["fixes"].items():
            fixed.setdefault(service, set()).update(rules)
    return {
        "selected": ids,
        "dropped": [i["id"] for i in ITEMS if i["id"] not in ids],
        "capacity": cap,
        "asked_weeks": asked,
        "spare_weeks": cap["available_weeks"] - asked,
        "fits": asked <= cap["available_weeks"],
        "metric_now": catalog.silver_or_better(catalog.scorecards()),
        "metric_after": catalog.silver_or_better(catalog.scorecards(fixed)),
        "services": len(catalog.SERVICES),
    }


def rules_note(ev: dict) -> str:
    cap = ev["capacity"]
    keep = ", ".join(ev["selected"]) or "nothing"
    out = (f"We have {cap['available_weeks']} engineer-weeks after leave and on-call "
           f"({cap['oncall_weeks']} weeks went to pages). The list costs {ev['asked_weeks']}. ")
    out += (f"It fits with {ev['spare_weeks']} spare. " if ev["fits"]
            else f"It is over by {-ev['spare_weeks']}, so something has to come out. ")
    out += (f"Selected: {keep}. Services at Silver or better go from {ev['metric_now']} "
            f"to {ev['metric_after']} of {ev['services']}.")
    return out
