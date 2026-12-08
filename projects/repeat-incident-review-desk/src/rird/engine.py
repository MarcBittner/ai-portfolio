import re
from datetime import date, timedelta

from rird.library import ACTIONS, AS_OF, FACTORS, INCIDENTS, ONCALL, REPLAY_LABELS, TEAMS

VERDICTS = {
    "PROCESS": "Process failure: an earlier fix existed on paper but was not verified in place",
    "RECURRENCE": "Recurrence despite a verified fix: the fix or its check covered too little",
    "NEW": "New failure mode: nothing earlier to learn from",
}
RANK = {"NEW": 0, "RECURRENCE": 1, "PROCESS": 2}
MECHANISMS = ("alert", "canary", "gate", "limit", "limiter", "test", "check", "runbook", "inventory", "review", "reviewer", "probe")
BLAME = ("human error", "careless", "negligen", "blame", "lazy", "should have known", "fault of", "operator error")
VAGUE = ("be more careful", "remind", "training", "pay attention", "try to", "more vigilant", "ensure better", "be careful")
BY_ID = {i["id"]: i for i in INCIDENTS}


def status_at(action: dict, when: date) -> str:
    if action["verified_on"] and action["verified_on"] <= when:
        return "verified"
    if action["closed_on"] and action["closed_on"] <= when:
        return "closed-unverified"
    return "overdue" if action["due"] < when else "open"


def analyse(inc: dict) -> dict:
    when = inc["date"]
    per = []
    for f in inc["factors"]:
        priors = [p for p in INCIDENTS if p["date"] < when and f in p["factors"]]
        rows = []
        for p in priors:
            acts = [a for a in ACTIONS if a["incident"] == p["id"] and a["factor"] == f]
            if not acts:
                rows.append({"incident": p["id"], "action": None, "status": "none", "text": "no action item was recorded", "late_days": 0})
            for a in acts:
                st = status_at(a, when)
                rows.append({"incident": p["id"], "action": a["id"], "status": st, "text": a["text"], "team": a["team"],
                             "late_days": max((when - a["due"]).days, 0) if st != "verified" else 0, "check": a["check"]})
        bad = [r for r in rows if r["status"] != "verified"]
        v = "PROCESS" if bad else "RECURRENCE" if rows else "NEW"
        per.append({"factor": f, "label": FACTORS[f], "verdict": v, "priors": rows, "unverified": bad})
    overall = max((x["verdict"] for x in per), key=RANK.__getitem__)
    return {"id": inc["id"], "title": inc["title"], "date": when.isoformat(), "sev": inc["sev"], "team": inc["team"],
            "verdict": overall, "meaning": VERDICTS[overall], "factors": per}


def business_days_after(d: date, n: int) -> date:
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def soc2(inc: dict, today: date = AS_OF) -> list[dict]:
    resolved = inc["date"]
    due = business_days_after(resolved, 5)
    pm = inc["postmortem_on"]
    items = [
        {"control": "CC7.3", "item": "Event evaluated and severity set", "ok": True, "detail": f"Sev {inc['sev']}, detected after {inc['detect_min']} min"},
        {"control": "CC7.4", "item": "Response recorded with time to resolve", "ok": True, "detail": f"resolved after {inc['resolve_min']} min"},
    ]
    if inc["sev"] <= 2:
        items.append({"control": "CC7.4", "item": "Customers notified (Sev 1-2)", "ok": inc["notified"],
                      "detail": "notice sent" if inc["notified"] else "no customer notice on record"})
    if pm:
        items.append({"control": "CC7.5", "item": "Postmortem within 5 business days", "ok": pm <= due,
                      "detail": f"held {pm.isoformat()}, due {due.isoformat()}"})
    else:
        late = today > due
        items.append({"control": "CC7.5", "item": "Postmortem within 5 business days", "ok": not late,
                      "detail": f"not held, due {due.isoformat()}" + (f", {(today - due).days} day{'s' if (today - due).days != 1 else ''} late" if late else "")})
    mine = [a for a in ACTIONS if a["incident"] == inc["id"]]
    items.append({"control": "CC7.5", "item": "Action items have owner and due date", "ok": all(a["team"] and a["due"] for a in mine),
                  "detail": f"{len(mine)} recorded" if mine else "none recorded yet"})
    return items


def agent_review(inc: dict) -> dict | None:
    c = inc["change"]
    if not c or c["author"] != "agent":
        return None
    independent = [r for r in c["reviewers"] if r != c["operator"]]
    return {"operator": c["operator"], "reviewers": c["reviewers"], "ok": bool(independent),
            "detail": ("independent reviewer present" if independent else
                       "no reviewer other than the operator" if c["reviewers"] else "no reviewer at all")}


def oncall() -> list[dict]:
    out = []
    for p in ONCALL:
        share = p["after_hours"] / p["pages"]
        flag = p["pages"] >= 25 or p["after_hours"] >= 10
        out.append(p | {"after_share": round(share, 2), "flag": flag})
    return out


def open_actions(today: date = AS_OF) -> list[dict]:
    rows = []
    for a in ACTIONS:
        st = status_at(a, today)
        if st != "verified":
            rows.append({"id": a["id"], "incident": a["incident"], "team": a["team"], "text": a["text"], "status": st,
                         "late_days": max((today - a["due"]).days, 0)})
    return sorted(rows, key=lambda r: -r["late_days"])


def lint_action(text: str) -> dict:
    low = text.lower()
    fails = []
    if not any(re.search(rf"\b{t.lower()}\b", low) for t in TEAMS):
        fails.append("names no owning team")
    if not (re.search(r"\b20\d\d-\d\d-\d\d\b", text) or re.search(r"\bwithin \d+ (days|weeks)\b", low)):
        fails.append("has no due date")
    if not re.search(r"\b(verified|measured|checked) by\b", low):
        fails.append("has no check that proves it works (say 'verified by ...')")
    if not any(re.search(rf"\b{m}\b", low) for m in MECHANISMS):
        fails.append("names no mechanism (alert, canary, gate, limit, test, runbook, review ...)")
    for v in VAGUE:
        if v in low:
            fails.append(f"relies on people being careful ('{v}')")
    return {"ok": not fails, "failures": fails}


def replay() -> list[dict]:
    return [{"id": i["id"], "want": REPLAY_LABELS[i["id"]], "got": (a := analyse(i))["verdict"],
             "ok": a["verdict"] == REPLAY_LABELS[i["id"]]} for i in INCIDENTS]


def evalset() -> dict:
    rows = replay()
    per = {}
    for r in rows:
        c = per.setdefault(r["want"], {"of": 0, "correct": 0})
        c["of"] += 1
        c["correct"] += r["ok"]
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "per_class": per, "rows": rows}


LINT_CASES = [
    ("vague", "Be more careful with certificates.", False),
    ("no check", "Platform adds an alert on certificate expiry within 14 days.", False),
    ("no owner", "Add a certificate inventory check, due 2026-12-04, verified by an expiry probe in staging.", False),
    ("complete", "Platform adds a certificate inventory and expiry alert, due 2026-12-04, verified by an expiry probe firing in staging.", True),
]


def lint_cases() -> list[dict]:
    return [{"case": n, "text": t, "ok": lint_action(t)["ok"] == want, "failures": lint_action(t)["failures"]} for n, t, want in LINT_CASES]
