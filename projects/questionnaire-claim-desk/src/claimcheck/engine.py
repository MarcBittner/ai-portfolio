"""Every answer is decided here from its evidence. All products, checks and dates are made up."""

from datetime import date, timedelta

TODAY = date(2026, 12, 30)
PRODUCTS = {"records": "Student records", "aid": "Financial aid", "giving": "Alumni giving"}
ROLES = {
    "owner": "Business owner of the product",
    "security": "Security director",
    "engineering": "Engineering lead",
    "sales": "Sales lead",
}
HIGH = 12
ALL = ("records", "aid", "giving")


def control(cid, question, evidence, age, limit, covers, result, harm, fix, rerun, finding=""):
    return {"id": cid, "question": question, "evidence": evidence, "age": age, "limit": limit, "covers": covers,
            "result": result, "harm": harm, "fix": fix, "rerun": rerun, "finding": finding}


# harm = (ease of attack, exposure, sensitivity of the data), each 1 to 3
CONTROLS = [
    control("mfa", "Is phishing-resistant multifactor sign-in required for all administrators?", "Identity provider policy export", 20, 92, ("records", "aid"), "pass", (3, 3, 3),
            "Require security keys for the remaining administrator accounts", "fail", "4 administrator accounts still sign in with a text message code"),
    control("access", "Are privileged accounts reviewed at least every quarter?", "Signed access review", 141, 92, ALL, "pass", (2, 2, 3),
            "Remove the leftover accounts and schedule the review", "fail", "2 accounts of people who left are still active"),
    control("pentest", "Has the product had an independent penetration test in the last 12 months?", "Tester's report and retest letter", 210, 365, ALL, "pass", (2, 3, 3), "Book the test", "pass"),
    control("vulns", "Are critical vulnerabilities fixed within 15 days?", "Scanner export against the deadline", 2, 30, ALL, "fail", (3, 3, 2),
            "Patch the 3 overdue findings, then confirm by rescan", "fail", "3 critical findings are past 15 days, the oldest by 22 days"),
    control("crypto", "Is customer data encrypted at rest?", "Cloud configuration check", 1, 30, ALL, "pass", (1, 2, 3), "Turn on encryption", "pass"),
    control("restore", "Are backups restore-tested every six months?", "Restore exercise record", 250, 183, ALL, "pass", (1, 2, 3),
            "Run a restore and time it", "pass"),
    control("tabletop", "Is the incident response plan exercised every year?", "Tabletop notes and action list", 90, 365, ALL, "pass", (2, 2, 2), "Hold the exercise", "pass"),
    control("tenant", "Is each college's data tested to be unreachable from another college?", "Automated isolation tests", 6, 30, ("records",), "pass", (2, 3, 3),
            "Scope every query by college and add the test to the release gate", "fail", "1 report endpoint returned another college's rows"),
    control("vendors", "Is every vendor with access to student data reviewed before renewal?", "Vendor register", 12, 92, ALL, "fail", (2, 2, 3),
            "Review the 2 vendors before their renewal", "fail", "2 of 14 vendors renewed without a review"),
    control("ai", "Are AI features tested for prompt injection before release?", "Red-team run for the AI assistant", None, 92, (), "none", (3, 2, 2),
            "Limit the assistant's tool permissions and add the injection tests to release", "fail", "An uploaded document made the assistant reveal another record"),
    control("logs", "Are security logs kept for at least one year?", "Log retention setting", 3, 92, ALL, "pass", (1, 1, 2), "Extend retention", "pass"),
    control("training", "Does every employee take security training each year?", "Training completion report", 60, 365, ALL, "pass", (2, 1, 2), "Assign the course", "pass"),
]
BY_ID = {c["id"]: c for c in CONTROLS}


class Refused(ValueError):
    pass


def day(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


def state_of(c, product, checked):
    if checked:
        return "proven" if c["rerun"] == "pass" else "failing"
    if c["result"] == "fail":
        return "failing"
    if c["result"] == "none":
        return "untested"
    if product not in c["covers"]:
        return "uncovered"
    return "stale" if c["age"] > c["limit"] else "proven"


def max_days(score):
    return 90 if score >= HIGH else 180


def accept(c, state, role, days):
    if state != "failing":
        raise Refused("Only a confirmed gap can be accepted. Run the check first." if state != "proven" else "There is no gap to accept here.")
    if role != "owner":
        raise Refused(f"{ROLES[role]} cannot accept this risk. Security advises; the business owner of the product accepts.")
    score = c["harm"][0] * c["harm"][1] * c["harm"][2]
    if days > max_days(score):
        raise Refused(f"A risk scored {score} may be accepted for at most {max_days(score)} days. Asked for {days}.")


def review(product, actions):
    checked, accepted, refusal = set(), {}, None
    for a in actions:
        c = BY_ID[a["control"]]
        if a["kind"] == "check":
            checked.add(c["id"])
            continue
        try:
            accept(c, state_of(c, product, c["id"] in checked), a["role"], a["days"])
            accepted[c["id"]] = a["days"]
        except Refused as e:
            refusal = {"control": c["id"], "why": str(e)}
    rows = [row(c, product, c["id"] in checked, accepted.get(c["id"])) for c in CONTROLS]
    gaps = sorted((r for r in rows if r["state"] != "proven"), key=lambda r: -r["score"])
    undecided = [r for r in gaps if r["state"] == "failing" and not r["accepted_until"]]
    totals = {
        "questions": len(rows),
        "proven": len(rows) - len(gaps),
        "unproven": len(gaps),
        "unchecked": sum(r["state"] != "failing" for r in gaps),
        "undecided": len(undecided),
        "accepted": sum(bool(r["accepted_until"]) for r in gaps),
    }
    return {"product": PRODUCTS[product], "today": day(0), "rows": rows, "totals": totals, "refusal": refusal, "brief": brief(product, totals, gaps)}


def row(c, product, checked, days):
    state = state_of(c, product, checked)
    score = c["harm"][0] * c["harm"][1] * c["harm"][2]
    age = 0 if checked else c["age"]
    seen = None if age is None else day(-age)
    name = PRODUCTS[product]
    until = day(days) if days else None
    if state == "proven":
        send, why = f"Yes. Evidence: {c['evidence'].lower()}, {seen}.", f"Covers {name} and is {age} days old (limit {c['limit']})."
    elif state == "stale":
        send, why = f"Not confirmed. Last shown on {seen}; being checked again.", f"The evidence is {age} days old. The limit is {c['limit']}."
    elif state == "uncovered":
        send, why = f"Not confirmed for {name}.", f"The evidence covers {', '.join(PRODUCTS[p] for p in c['covers'])} only."
    elif state == "untested":
        send, why = "Not confirmed. No test has been run yet.", "There is no evidence at all."
    else:
        send = f"No. Fix planned: {c['fix'].lower()}." + (f" The risk is accepted by the product's business owner until {until}." if until else "")
        why = c["finding"] + "."
    return {"id": c["id"], "question": c["question"], "state": state, "score": score, "high": score >= HIGH, "send": send, "why": why,
            "evidence": c["evidence"], "fix": c["fix"], "accepted_until": until, "max_days": max_days(score)}


def brief(product, totals, gaps):
    lines = [f"{PRODUCTS[product]}, {day(0)}: {totals['proven']} of {totals['questions']} answers can be sent as Yes.",
             f"{totals['unchecked']} need a check before we can say anything. {totals['undecided']} confirmed gaps wait for a business owner's decision."]
    for r in gaps[:3]:
        if r["accepted_until"]:
            step = f"accepted until {r['accepted_until']}; fix: {r['fix'].lower()}"
        elif r["state"] == "failing":
            step = f"decide: fix ({r['fix'].lower()}) or accept for at most {r['max_days']} days"
        else:
            step = "run the check"
        lines.append(f"Risk {r['score']} of 27: {r['question']} Next: {step}.")
    return lines
