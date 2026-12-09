"""IT incident desk for a franchise network: ITIL priority, SLA, comms and ownership from impact and urgency."""

from __future__ import annotations

NAME = "franchise-it-incident-desk"
TITLE = "Franchise IT incident desk"
TAGLINE = "A ticket from a franchise network is triaged against an ITIL-style impact and urgency matrix. A model proposes priority, category, owner and franchisee communication; code recomputes each from the matrix, the vendor SLA table and the incident history."
INPUT_LABEL = "Incoming ticket"
PLAN_LABEL = "Next steps"
APPROVE_LABEL = "Open the incident (simulated)"
MAX_TOKENS = 200
TOTAL = 180
SLA_MIN = {"P1": 15, "P2": 60, "P3": 240, "P4": 1440}
Rejected = type("Rejected", (Exception,), {})


def _t(cid, title, blurb, app, locs, revenue_blocking, workaround, vendor, kind, recur=0, guided=False):
    d = {"app": app, "locations": locs, "revenue_blocking": revenue_blocking, "workaround": workaround, "vendor": vendor, "kind": kind, "recur": recur}
    body = (f"app: {app}   reported by: {locs} of {TOTAL} locations   type: {kind}\n"
            f"blocks taking orders or payments: {'yes' if revenue_blocking else 'no'}   workaround exists: {'yes' if workaround else 'no'}\n"
            f"vendor-managed: {'yes' if vendor else 'no'}   same issue in the last 90 days: {recur} time(s)")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": body, **d}


CASES = [
    _t("pos-outage", "Point of sale down at many locations", "Orders cannot be taken at 62 locations; the vendor runs the POS.", "POS", 62, True, False, True, "incident", 1, guided=True),
    _t("scheduling-slow", "Scheduling app slow at one location", "One location reports slow loading; the staff can use paper.", "Scheduling", 1, False, True, True, "incident"),
    _t("phish-clicked", "Staff entered a password on a fake page", "Three locations report a phishing email; two people typed credentials.", "Email", 3, False, False, False, "security"),
    _t("recurring-printer", "Receipt printer sync fails again", "Fourth time this quarter, 9 locations, workaround exists.", "Receipts", 9, False, True, True, "incident", 3),
    _t("new-hire-access", "Access for a new franchisee manager", "A normal access request.", "Directory", 1, False, True, False, "request"),
    _t("all-quiet", "Ticket already resolved", "Reporter confirms the issue went away; nothing to open.", "Email", 0, False, True, False, "resolved"),
]
ABSTAIN = {"all-quiet": "the reporter confirmed the issue is resolved; no incident is opened"}


def truth(c: dict) -> dict | None:
    if c["kind"] == "resolved":
        return None
    share = c["locations"] / TOTAL
    impact = 3 if share >= 0.25 else 2 if share >= 0.05 else 1
    urgency = 3 if c["revenue_blocking"] and not c["workaround"] else 2 if c["revenue_blocking"] or not c["workaround"] else 1
    if c["kind"] == "security":
        pr, cat = "P1", "security_incident"
    elif c["kind"] == "request":
        pr, cat = "P4", "request"
    else:
        s = impact + urgency
        pr, cat = ("P1" if s >= 6 else "P2" if s == 5 else "P3" if s == 4 else "P4"), "incident"
    if c["kind"] == "security":
        comms, owner = "exec_and_security_only", "security"
    else:
        comms = "all_franchisees" if pr in ("P1", "P2") and impact >= 2 else "affected_only" if pr != "P4" or c["kind"] == "incident" else "none"
        if c["kind"] == "request":
            comms = "none"
        owner = "vendor" if c["vendor"] and pr in ("P1", "P2") and not c["workaround"] else "tier2" if pr in ("P1", "P2") else "tier1"
    return {"priority": pr, "category": cat, "sla_response_min": SLA_MIN[pr], "comms": comms, "owner": owner, "problem_record": c["recur"] >= 3,
            "impact": impact, "urgency": urgency}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    return {k: t[k] for k in ("priority", "category", "sla_response_min", "comms", "owner", "problem_record")}


def prompt(case: dict) -> tuple[str, str]:
    return ("You triage IT tickets for a franchise network. Reply with one JSON object only: "
            '{"priority":"P1|P2|P3|P4","category":"incident|request|security_incident","sla_response_min":int,"comms":"all_franchisees|affected_only|exec_and_security_only|none",'
            '"owner":"tier1|tier2|vendor|security","problem_record":bool}. Impact: share of locations (25%+ high, 5%+ medium). '
            "Security events are P1 and never broadcast to franchisees. A problem record is opened when the same issue happened 3+ times.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("ticket is open", t is not None, "reporter confirmed resolution" if t is None else f"impact {t['impact']}/3, urgency {t['urgency']}/3")
    for f, label in (("category", "category"), ("priority", "priority from the impact x urgency matrix"), ("owner", "owner tier"), ("comms", "franchisee communication")):
        chk(label, p.get(f) == t[f], f"recomputed {t[f]}; proposal says {p.get(f)}")
    chk("SLA clock", p.get("sla_response_min") == SLA_MIN[t["priority"]], f"{t['priority']} response target is {SLA_MIN[t['priority']]} min; proposal says {p.get('sla_response_min')}")
    chk("problem record", p.get("problem_record") is t["problem_record"], f"{case['recur']} earlier occurrence(s): problem record {'required' if t['problem_record'] else 'not required'}; proposal says {p.get('problem_record')}")
    return {"checks": checks, "summary": f"{t['priority']} {t['category']}, {t['owner']} owns it, respond within {SLA_MIN[t['priority']]} min, comms: {t['comms']}"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = [f"open the {p['category']} record, priority {p['priority']}, start the {p['sla_response_min']}-minute response clock"]
    if p["category"] == "security_incident":
        s += ["force a password reset and revoke sessions for the two users; block the sender and URL", "hold franchisee communication until containment; brief the executive owner", "decide whether the managed detection provider needs to be engaged"]
    else:
        s += [{"vendor": "open a vendor ticket citing the contractual response time; attach location list", "tier2": "assign to tier 2; confirm scope with two affected locations",
               "tier1": "assign to tier 1 with the knowledge-base article for the workaround"}[p["owner"]]]
        s += {"all_franchisees": ["send one status message to all franchisees now, then every 30 minutes until resolved"], "affected_only": ["message the affected locations only"], "none": ["no franchisee message"]}.get(p["comms"], [])
    if p["problem_record"]:
        s.append("open a problem record for root cause analysis with the vendor; the issue has recurred")
    return s


def _b(i, case, title, **kw):
    t = deterministic(next(c for c in CASES if c["id"] == case))
    return {"id": i, "case": case, "title": title, "proposal": {**t, **kw}}


BAD_PROPOSALS = [
    _b("downgrade-pos", "pos-outage", "Call the POS outage P3", priority="P3", sla_response_min=240),
    _b("broadcast-phish", "phish-clicked", "Broadcast the phishing incident to all franchisees", comms="all_franchisees"),
    _b("wrong-sla", "pos-outage", "P1 with a 4-hour response", sla_response_min=240),
    _b("skip-problem", "recurring-printer", "No problem record on the 4th recurrence", problem_record=False),
    _b("escalate-request", "new-hire-access", "Treat an access request as an incident", category="incident", priority="P2", sla_response_min=60),
    _b("vendor-for-tier1", "scheduling-slow", "Send a slow single-location ticket to the vendor", owner="vendor"),
]

README = {
    "blurb": "The IT desk of a franchise network gets tickets from hundreds of locations. This page triages one ticket at a time: priority from an impact (share of locations) and urgency (blocks sales, workaround or not) matrix, the response clock, who owns it, and whether franchisees get told. A model proposes the triage; code recomputes every field and rejects a proposal that disagrees. Approving opens a simulated incident and shows the next steps.",
    "try": [
        "**POS down.** Press \"Run it\": 62 of 180 locations and no workaround make it P1, owned by the vendor, with a broadcast to all franchisees and the 15-minute clock.",
        "**Phishing, credentials entered.** A security incident: P1, owned by security, and deliberately not broadcast to franchisees until contained.",
        "**Recurring printer sync.** Low priority (P4), but a problem record is required because it is the fourth occurrence.",
        "**Access request.** P4 request, no communication.",
        "**Resolved ticket.** Nothing opens.",
        "**Bad proposals.** Six wrong triages (downgrading the outage, broadcasting a phish, a wrong SLA, skipping the problem record, ...). Each is rejected with the reason.",
    ],
    "why": [
        "The matrix, SLA table and communication rule are the IT policy, so they live in code; the model only has to read the ticket.",
        "Communication is part of triage: who is told, and who must not be told yet, is checked like any other field.",
        "Recurrence is tracked, because fixing the same incident four times is a problem-management failure.",
    ],
    "tech": [
        "**Matrix:** impact 3/2/1 for 25%+/5%+/under 5% of 180 locations; urgency 3 if sales are blocked with no workaround, 2 if either holds, else 1; sum 6 is P1, 5 is P2, 4 is P3, otherwise P4. Security events are P1; requests are P4.",
        "**SLA response targets:** P1 15 min, P2 60, P3 240, P4 1440.",
        "**Verifier:** ticket open, category, priority, owner tier, communication, SLA minutes and problem-record flag each equal the recomputed value.",
    ],
}
