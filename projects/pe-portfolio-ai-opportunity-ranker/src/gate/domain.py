"""Rank AI automation opportunities in a private-equity portfolio company by payback, after gating on data readiness and security review."""

from __future__ import annotations

NAME = "pe-portfolio-ai-opportunity-ranker"
TITLE = "Portfolio company AI opportunity ranker"
TAGLINE = "A portfolio company's finance and operations processes each have hours, a loaded rate, an automatable share and a build cost. A model proposes which opportunities are gated and the payback order; code recomputes savings and payback in whole dollars and months."
INPUT_LABEL = "Candidate processes from the discovery sessions"
PLAN_LABEL = "Engagement plan"
APPROVE_LABEL = "Share the shortlist with the client (simulated)"
MAX_TOKENS = 240
Rejected = type("Rejected", (Exception,), {})


def _p(i, name, hours, rate, pct, cost, data=True, review=True):
    return {"id": i, "name": name, "hours": hours, "rate": rate, "pct": pct, "cost": cost, "data_ready": data, "security_reviewed": review}


def _case(cid, title, blurb, ps, guided=False):
    lines = [f"{p['id']}  {p['name']:28} {p['hours']:>4} h/month at ${p['rate']}/h  automatable {p['pct']}%  build ${p['cost']}  data ready {'yes' if p['data_ready'] else 'no'}  security review {'done' if p['security_reviewed'] else 'open'}" for p in ps]
    lines.append("rules: annual savings = hours*12*rate*automatable%; payback months = ceil(build*12/annual savings); an opportunity with data not ready or an open security review is gated and not ranked; rank the rest by payback, then by savings")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "ps": ps, "body": "\n".join(lines)}


CASES = [
    _case("distribution-co", "Distribution company", "A mid-market distributor owned by a PE firm: finance close, AP, collections, forecasting and a customer portal.",
          [_p("o1", "AP invoice coding", 300, 45, 60, 60_000), _p("o2", "month-end variance commentary", 120, 90, 50, 30_000), _p("o3", "collections prioritisation", 200, 55, 40, 50_000),
           _p("o4", "demand forecast refresh", 80, 100, 30, 90_000, data=False), _p("o5", "customer quote assistant", 150, 60, 70, 40_000, review=False)], guided=True),
    _case("services-co", "Services company", "A staffing business: timesheets, billing and a reporting dashboard.",
          [_p("s1", "timesheet exception chase", 220, 38, 65, 45_000), _p("s2", "invoice generation checks", 160, 50, 55, 35_000), _p("s3", "board dashboard refresh", 40, 120, 80, 70_000)]),
    _case("not-ready", "Nothing ready yet", "Every candidate is waiting on data or on security review.",
          [_p("n1", "claims intake summaries", 100, 60, 50, 40_000, data=False), _p("n2", "vendor onboarding checks", 90, 55, 60, 30_000, review=False)]),
]
ABSTAIN = {"not-ready": "no opportunity passes the data and security gates; the first engagement step is data readiness, not a build"}


def savings(p: dict) -> int:
    return p["hours"] * 12 * p["rate"] * p["pct"] // 100


def payback(p: dict) -> int:
    s = savings(p)
    return -(-p["cost"] * 12 // s)


def truth(case: dict) -> dict:
    gated = [p["id"] for p in case["ps"] if not (p["data_ready"] and p["security_reviewed"])]
    ok = [p for p in case["ps"] if p["id"] not in gated]
    ok.sort(key=lambda p: (payback(p), -savings(p), p["id"]))
    return {"gated": gated, "ranked": [p["id"] for p in ok], "payback_months": {p["id"]: payback(p) for p in ok}, "annual_savings": {p["id"]: savings(p) for p in ok}}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if not t["ranked"]:
        return None
    top = t["ranked"][0]
    return {"gated": t["gated"], "ranked": t["ranked"], "top_annual_savings": t["annual_savings"][top], "top_payback_months": t["payback_months"][top]}


def prompt(case: dict) -> tuple[str, str]:
    return ("You scope the first AI engagement for a private equity portfolio company. Reply with one JSON object only: "
            '{"gated":[ids with data not ready or security review open],"ranked":[remaining ids, best payback first, ties broken by higher annual savings],'
            '"top_annual_savings":int dollars for the first-ranked id,"top_payback_months":int months for the first-ranked id, rounded up}. '
            "Annual savings = hours*12*rate*automatable%/100 rounded down.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {x["id"] for x in case["ps"]}
    for f in ("gated", "ranked"):
        v = p.get(f)
        chk(f"{f} are processes in this list", isinstance(v, list) and set(v) <= ids, f"{f}={v!r}")
    chk("gated by data and security review", sorted(p["gated"]) == sorted(t["gated"]), f"gated: {t['gated'] or 'none'}; proposal lists {p['gated']}")
    chk("payback ranking", p["ranked"] == t["ranked"], "payback months " + ", ".join(f"{k} {v}" for k, v in t["payback_months"].items()) + f"; order {t['ranked']}; proposal says {p['ranked']}")
    top = t["ranked"][0]
    chk("top opportunity savings", p.get("top_annual_savings") == t["annual_savings"][top], f"{top} saves ${t['annual_savings'][top]} a year; proposal says {p.get('top_annual_savings')}")
    chk("top opportunity payback", p.get("top_payback_months") == t["payback_months"][top], f"{top} pays back in {t['payback_months'][top]} months; proposal says {p.get('top_payback_months')}")
    return {"checks": checks, "summary": f"start with {top}: ${t['annual_savings'][top]:,} a year, payback {t['payback_months'][top]} months; {len(t['gated'])} gated"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    names = {x["id"]: x["name"] for x in case["ps"]}
    s = [f"build first: {names[p['ranked'][0]]}, with the finance lead as the named owner and a before and after measure agreed up front"]
    if len(p["ranked"]) > 1:
        s.append("queue next: " + ", ".join(names[i] for i in p["ranked"][1:]))
    if p["gated"]:
        s.append("unblock before scoping: " + ", ".join(names[i] for i in p["gated"]) + " (data access or security review)")
    s.append("deliver with an evaluation set, an access policy and a short adoption plan, so the client team can run and extend it")
    return s


BAD_PROPOSALS = [
    {"id": "ranks-gated", "case": "distribution-co", "title": "Ranks the forecast whose data is not ready",
     "proposal": {"gated": ["o5"], "ranked": ["o4", "o2", "o1", "o3"], "top_annual_savings": 129_600, "top_payback_months": 4}},
    {"id": "wrong-order", "case": "distribution-co", "title": "Orders by savings, not payback",
     "proposal": {"gated": ["o4", "o5"], "ranked": ["o1", "o2", "o3"], "top_annual_savings": 97_200, "top_payback_months": 8}},
    {"id": "wrong-savings", "case": "distribution-co", "title": "Savings without the automatable share",
     "proposal": {"gated": ["o4", "o5"], "ranked": ["o2", "o1", "o3"], "top_annual_savings": 129_600, "top_payback_months": 3}},
    {"id": "payback-rounded-down", "case": "services-co", "title": "Payback rounded down",
     "proposal": {"gated": [], "ranked": ["s2", "s1", "s3"], "top_annual_savings": 52_800, "top_payback_months": 7}},
    {"id": "invented-process", "case": "services-co", "title": "Cites a process that is not on the list",
     "proposal": {"gated": [], "ranked": ["s2", "s1", "s9"], "top_annual_savings": 52_800, "top_payback_months": 8}},
]

README = {
    "blurb": "An applied AI practice for private equity firms starts by choosing the first thing to build in a portfolio company. This page ranks candidate processes from discovery sessions with finance and operations: hours per month, a loaded rate, how much is automatable and the build cost. A model proposes which opportunities are gated (data not ready, or security review still open) and the payback order. Code recomputes annual savings and payback in whole dollars and months, and rejects any proposal that disagrees. Sharing the shortlist is simulated.",
    "try": [
        "**Distribution company.** Press \"Run it\": the forecast waits on data, the quote assistant on a security review, and the other three are ranked by payback.",
        "**Services company.** All three pass the gates and are ranked.",
        "**Nothing ready yet.** No build is proposed; the first step is data readiness.",
        "**Bad proposals.** Five wrong shortlists (a gated item ranked, ordered by savings, the automatable share ignored, payback rounded down, an invented process). Each is rejected with the reason.",
    ],
    "why": [
        "A shortlist the client's finance team can recompute on a napkin is trusted; one it cannot is not.",
        "Security and data readiness are gates, not scores, so an exciting idea cannot jump the queue.",
        "The plan names an owner, a measure agreed up front and what the client team keeps afterwards.",
    ],
    "tech": [
        "**Savings:** hours x 12 x rate x automatable percent / 100, rounded down, in dollars a year.",
        "**Payback:** build cost x 12 / annual savings, rounded up, in months; ties break on higher savings.",
        "**Verifier:** ids exist, the gated set, the order and the first-ranked savings and payback equal the recomputed values.",
    ],
}
