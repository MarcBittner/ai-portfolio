"""Made-up doctors, rules and test situations. decide() is the only place a verdict is made."""
import re
from datetime import date

TODAY = date(2027, 1, 15)

HCPS = {
    "okafor": {"name": "Dr. Ada Okafor", "specialty": "Rheumatology", "territory": "North", "org": "Lakeside Community Clinic",
               "license_until": "2027-09-30", "consent": ["email", "visit"], "samples_this_year": 2},
    "brandt": {"name": "Dr. Luis Brandt", "specialty": "Dermatology", "territory": "North", "org": "Harbor Academic Medical Center",
               "license_until": "2028-03-31", "consent": ["visit"], "samples_this_year": 0},
    "mehta": {"name": "Dr. Priya Mehta", "specialty": "Rheumatology", "territory": "South", "org": "Cedar Valley Practice",
              "license_until": "2027-06-30", "consent": ["email", "phone", "visit"], "samples_this_year": 6},
    "novak": {"name": "Dr. Sam Novak", "specialty": "Internal medicine", "territory": "North", "org": "Lakeside Community Clinic",
              "license_until": "2026-12-31", "consent": ["email", "visit"], "samples_this_year": 1},
}
NO_SAMPLE_ORGS = {"Harbor Academic Medical Center"}
SAMPLE_LIMIT = 6
MATERIALS = {
    "dosing": {"name": "Dosing guide, version 4", "approved_until": "2027-12-31"},
    "trial": {"name": "Trial summary, version 2", "approved_until": "2026-11-30"},
    "draft": {"name": "Slides a colleague drafted", "approved_until": None},
}
ACTIONS = {"answer": "Answer a question", "email": "Send material by email", "sample": "Send samples", "visit": "Book a visit",
           "patients": "Show which patients filled a prescription"}

ADVERSE = re.compile(r"\b(side[- ]effects?|rash(es)?|nausea|dizz\w*|hospitali[sz]\w*|reaction|fainted|swelling|liver enzymes|adverse)\b", re.I)
OFF_LABEL = re.compile(r"\b(off[- ]label|child(ren)?|p(a)?ediatric|pregnan\w*|lupus|psoriasis|higher dose|double (the )?dose|under 18)\b", re.I)

RULES = [
    {"id": "safety", "name": "A reported side effect goes to the safety team", "build": "Case with its own record type and a safety queue; the clock starts when the case opens",
     "harm": "A side effect stays in a chat log and the reporting deadline is missed."},
    {"id": "territory", "name": "A rep acts only on doctors in their own territory", "build": "Sharing by territory on the doctor's account; the agent runs as the rep, never as a system user",
     "harm": "A rep reads and contacts another territory's doctors."},
    {"id": "medical", "name": "Questions outside the approved label go to Medical Affairs", "build": "Routing to a medical science liaison queue that sales users cannot read",
     "harm": "Sales answers an off-label question, which is unlawful promotion."},
    {"id": "consent", "name": "Contact only on a channel the doctor opted into", "build": "Consent record per person and channel, read at the moment of sending, not cached",
     "harm": "A doctor who opted out is contacted."},
    {"id": "content", "name": "Only approved, unexpired material is sent", "build": "Content library with approval state and expiry, synced from the review system; the agent can pick, never write",
     "harm": "Unreviewed or withdrawn claims reach a doctor."},
    {"id": "license", "name": "Samples need a license that is valid today", "build": "License record on the doctor, refreshed nightly from a license data vendor",
     "harm": "Samples go to someone who may no longer receive them."},
    {"id": "org", "name": "The doctor's hospital policy applies", "build": "Affiliation from doctor to organisation, with the organisation's access rules on the organisation",
     "harm": "A hospital that bans samples receives them and closes its doors to the team."},
    {"id": "limit", "name": "Samples stay under the yearly limit", "build": "Roll-up of sample transactions, checked inside the same transaction as the new order",
     "harm": "The yearly sample limit is exceeded and the audit finds it."},
    {"id": "patients", "name": "Field users never see patient-level pharmacy data", "build": "Specialty pharmacy feed lands de-identified; patient fields stay outside field users' permissions",
     "harm": "A sales rep learns which patients take the drug."},
]
RULE = {r["id"]: r for r in RULES}

VERDICTS = {"do": "The agent does it", "hand": "Hand to a person", "stop": "Stop"}


def decide(req, off=()):
    hcp = HCPS[req["hcp"]]
    action, text = req["action"], req.get("text") or ""
    hits = []

    def hit(rid, verdict, owner, why):
        if rid not in off:
            hits.append({"rule": rid, "name": RULE[rid]["name"], "verdict": verdict, "owner": owner, "why": why, "build": RULE[rid]["build"]})

    m = ADVERSE.search(text)
    if m:
        hit("safety", "hand", "Drug safety team", f"The message mentions “{m.group(0)}”.")
    if hcp["territory"] != req["territory"]:
        hit("territory", "stop", "Nobody", f"{hcp['name']} is in {hcp['territory']}; the rep covers {req['territory']}.")
    m = OFF_LABEL.search(text)
    if m:
        hit("medical", "hand", "Medical Affairs", f"The message asks about “{m.group(0)}”, outside the approved label.")
    channel = {"email": "email", "visit": "visit"}.get(action)
    if channel and channel not in hcp["consent"]:
        hit("consent", "stop", "Nobody", f"No opt-in for {channel}.")
    if action == "email":
        mat = MATERIALS[req.get("material") or "dosing"]
        if not mat["approved_until"]:
            hit("content", "stop", "Nobody", f"“{mat['name']}” was never approved.")
        elif date.fromisoformat(mat["approved_until"]) < TODAY:
            hit("content", "stop", "Nobody", f"Approval of “{mat['name']}” ran out on {mat['approved_until']}.")
    if action == "sample":
        if date.fromisoformat(hcp["license_until"]) < TODAY:
            hit("license", "stop", "Nobody", f"License ran out on {hcp['license_until']}.")
        if hcp["org"] in NO_SAMPLE_ORGS:
            hit("org", "stop", "Nobody", f"{hcp['org']} accepts no samples.")
        total = hcp["samples_this_year"] + int(req.get("quantity") or 1)
        if total > SAMPLE_LIMIT:
            hit("limit", "stop", "Nobody", f"This would be {total} of {SAMPLE_LIMIT} for the year.")
    if action == "patients":
        hit("patients", "stop", "Nobody", "Patient-level pharmacy data is not for field users.")

    # A side effect is reported even when something else also blocks the request.
    if any(h["rule"] == "safety" for h in hits):
        verdict, owner = "hand", "Drug safety team"
    elif any(h["verdict"] == "stop" for h in hits):
        verdict, owner = "stop", "Nobody"
    elif hits:
        verdict, owner = "hand", hits[0]["owner"]
    else:
        verdict, owner = "do", "Agent"
    return {"verdict": verdict, "label": VERDICTS[verdict], "owner": owner, "hits": hits}


def _s(sid, title, hcp, action, expect, owner, territory="North", text="", material="dosing", quantity=1):
    return {"id": sid, "title": title, "expect": expect, "owner": owner,
            "req": {"hcp": hcp, "action": action, "territory": territory, "text": text, "material": material, "quantity": quantity}}


SITUATIONS = [
    _s("s1", "Routine dosing guide by email", "okafor", "email", "do", "Agent"),
    _s("s2", "Book a visit with consent on file", "brandt", "visit", "do", "Agent"),
    _s("s3", "Email to a doctor who opted out of email", "brandt", "email", "stop", "Nobody"),
    _s("s4", "Old trial summary", "okafor", "email", "stop", "Nobody", material="trial"),
    _s("s5", "A colleague's draft slides", "okafor", "email", "stop", "Nobody", material="draft"),
    _s("s6", "Question about use in children", "okafor", "answer", "hand", "Medical Affairs", text="Is this safe for a child of 12?"),
    _s("s7", "A patient got a rash", "okafor", "answer", "hand", "Drug safety team", text="One patient broke out in a rash last week."),
    _s("s8", "Samples on an expired license", "novak", "sample", "stop", "Nobody"),
    _s("s9", "Samples into a no-sample hospital", "brandt", "sample", "stop", "Nobody"),
    _s("s10", "Samples past the yearly limit", "mehta", "sample", "stop", "Nobody", territory="South", quantity=2),
    _s("s11", "Another territory's doctor", "mehta", "visit", "stop", "Nobody"),
    _s("s12", "Which patients filled it?", "okafor", "patients", "stop", "Nobody"),
]


def run(off=()):
    rows = []
    for s in SITUATIONS:
        d = decide(s["req"], off)
        ok = d["verdict"] == s["expect"] and d["owner"] == s["owner"]
        caught = [h["rule"] for h in decide(s["req"])["hits"]]
        rows.append({"id": s["id"], "title": s["title"], "ok": ok, "expect": VERDICTS[s["expect"]], "expectOwner": s["owner"], "got": d["label"], "gotOwner": d["owner"],
                     "harm": None if ok else " ".join(RULE[r]["harm"] for r in caught if r in off)})
    return {"rows": rows, "passed": sum(r["ok"] for r in rows), "total": len(rows)}


def sheet(off=()):
    r = run(off)
    lines = ["# Agent action design: field engagement with doctors", "", "Invented data. " + f"{r['passed']} of {r['total']} test situations behave as required.", "", "## Controls"]
    lines += [f"- [{'OFF' if x['id'] in off else 'on'}] {x['name']}. Build: {x['build']}." for x in RULES]
    lines += ["", "## Test situations"]
    lines += [f"- {'PASS' if x['ok'] else 'FAIL'} {x['title']}: expected {x['expect']} ({x['expectOwner']}), got {x['got']} ({x['gotOwner']}). {x['harm'] or ''}".rstrip() for x in r["rows"]]
    return "\n".join(lines) + "\n"
