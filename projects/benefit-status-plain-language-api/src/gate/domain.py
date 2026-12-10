"""Benefits application status: a case record in, a plain-language explanation out,
checked against the record before an applicant can see it."""

from __future__ import annotations

import re
from datetime import date

NAME = "benefit-status-plain-language-api"
TITLE = "Benefits application status, explained in plain language and checked"
TAGLINE = ("A status like VERIF_PEND tells an applicant nothing, and a model that explains it can invent a deadline or promise money. "
           "This API lets a model write the message, then code checks it against the case record before anyone sees it.")
INPUT_LABEL = "Case record (what the eligibility system holds)"
PLAN_LABEL = "What happens next"
APPROVE_LABEL = "Send this message to the applicant (simulated)"
MAX_TOKENS = 220
MAX_GRADE = 8.0
Rejected = type("Rejected", (Exception,), {})

DOCS = {
    "pay_stubs": ("pay stubs from the last 30 days", ("pay stub",)),
    "proof_of_address": ("something that shows your address", ("your address",)),
    "photo_id": ("a photo ID", ("photo id",)),
    "rent_receipt": ("a rent receipt or lease", ("rent receipt", "lease")),
    "bank_statement": ("a bank statement", ("bank statement",)),
}

PROGRAMS = {"food": "food benefits", "health": "health coverage", "cash": "cash aid"}


def _case(ref, cid, title, blurb, program, code, guided=False, **facts):
    rec = {"ref": ref, "program": program, "status_code": code, "missing_documents": [], "deadline": None,
           "monthly_amount": None, "start_date": None, "denial_reason": None, "appeal_by": None}
    rec.update(facts)
    body = "\n".join(f"{k}: {v if v not in (None, []) else '-'}" for k, v in rec.items())
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "record": rec, "body": body}


CASES = [
    _case("A-1001", "documents-needed", "Waiting on two documents", "The most common status, and the one with a deadline to miss.",
          "food", "VERIF_PEND", True, missing_documents=["pay_stubs", "proof_of_address"], deadline="2027-01-08"),
    _case("A-1002", "approved", "Approved", "An amount and a start date. Both must be exact.",
          "food", "APPROVED", monthly_amount=292, start_date="2027-01-01"),
    _case("A-1003", "denied", "Not approved, can appeal", "A denial must say why and how long the person has to appeal.",
          "health", "DENIED", denial_reason="your income is over the limit for this program", appeal_by="2027-03-09"),
    _case("A-1004", "interview-needed", "Interview needed", "One action, one date.",
          "cash", "INTERVIEW_REQ", deadline="2026-12-22"),
    _case("A-1005", "under-review", "Still being reviewed", "No decision yet, so the message must not hint at one.",
          "food", "IN_REVIEW"),
    _case("A-1006", "record-conflict", "The record contradicts itself", "Approved, with a denial reason. No message should be written.",
          "health", "APPROVED", denial_reason="your income is over the limit for this program", monthly_amount=0),
]
ABSTAIN = {"record-conflict": "The record says APPROVED and also carries a denial reason. No message is written; a caseworker has to fix the record first."}


def nice(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def facts(case: dict) -> dict:
    r = case["record"]
    return {"program": PROGRAMS[r["program"]], "status": r["status_code"],
            "documents": [DOCS[d][0] for d in r["missing_documents"]],
            "send_by": nice(r["deadline"]) if r["deadline"] else None,
            "monthly_amount": f"${r['monthly_amount']}" if r["monthly_amount"] else None,
            "starts": nice(r["start_date"]) if r["start_date"] else None,
            "reason": r["denial_reason"], "appeal_by": nice(r["appeal_by"]) if r["appeal_by"] else None}


def template(case: dict) -> str:
    f = facts(case)
    p, s = f["program"], f["status"]
    if s == "VERIF_PEND":
        docs = " and ".join(f["documents"])
        return (f"We need more from you to finish your {p} application. Please send {docs}. "
                f"Send them by {f['send_by']}. If you need help, call your county office.")
    if s == "APPROVED":
        return (f"Good news. You are approved for {p}. You will see {f['monthly_amount']} each month. "
                f"It starts on {f['starts']}. You do not need to do anything now.")
    if s == "DENIED":
        return (f"You were not approved for {p}. This is because {f['reason']}. "
                f"If you think this is wrong, you can appeal. You must ask by {f['appeal_by']}.")
    if s == "INTERVIEW_REQ":
        return (f"We need to talk with you about your {p} application. Please set up a phone interview. "
                f"Do this by {f['send_by']}. Call your county office to pick a time.")
    return (f"We got your {p} application. We are still looking at it. There is no decision yet. "
            "You do not need to do anything now. We will write to you when we know more.")


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    return {"message": template(case)}


def prompt(case: dict) -> tuple[str, str]:
    f = facts(case)
    lines = "\n".join(f"{k}: {v}" for k, v in f.items() if v not in (None, []))
    return ("You write a short status message to a person who applied for public benefits. Use short sentences and everyday words, "
            "about a 6th grade reading level. Say only what the facts say: name every document listed and no others, write dates exactly "
            "as given, never promise an outcome. Status codes: VERIF_PEND = we need documents; APPROVED = approved; DENIED = not approved "
            "(say why, say they can appeal and by when); INTERVIEW_REQ = they must set up an interview; IN_REVIEW = no decision yet. "
            'Never print the status code. Reply with one JSON object only: {"message": "..."}', lines)


_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_DATE = re.compile(rf"\b(?:{_MONTHS})\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,\s*\d{{4}})?|\b\d{{4}}-\d\d-\d\d\b|\b\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?\b")
_MONEY = re.compile(r"\$\s?\d[\d,]*(?:\.\d\d)?")
_JARGON = ("pursuant", "adjudicat", "determination", "verification", "recertif", "ineligib", "remit", "hereby",
           "verif_pend", "in_review", "interview_req", "submission of")
_PROMISE = re.compile(r"\b(guarantee\w*|will (?:be|get) approved|will likely|should be approved|you will qualify|almost certainly|don't worry|do not worry)\b")


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _syllables(word: str) -> int:
    w = word.lower()
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(n, 1)


def grade(text: str) -> float:
    """Flesch-Kincaid grade level."""
    words = re.findall(r"[A-Za-z']+", text)
    if not words:
        return 99.0
    g = 0.39 * len(words) / max(len(sentences(text)), 1) + 11.8 * sum(map(_syllables, words)) / len(words) - 15.59
    return round(max(g, 0.0), 1)


def _status_ok(status: str, low: str) -> bool:
    denied = bool(re.search(r"\b(not approved|denied|turned down)\b", low))
    approved = bool(re.search(r"\bapproved\b", re.sub(r"\bnot (?:been |yet )?approved\b", "", low)))
    if status == "APPROVED":
        return approved and not denied
    if status == "DENIED":
        return denied and not approved
    if approved or denied:
        return False
    if status == "VERIF_PEND":
        return bool(re.search(r"\b(need|send)\b", low))
    if status == "INTERVIEW_REQ":
        return "interview" in low
    return bool(re.search(r"\b(still|no decision|reviewing|looking at)\b", low))


def results(case: dict, text: str) -> list[dict]:
    """Every check, pass or fail. verify() stops the message on the first failure."""
    f, r, low = facts(case), case["record"], text.lower()
    out = []

    def add(cid, name, ok, detail):
        out.append({"id": cid, "name": name, "ok": bool(ok), "detail": detail})

    add("status", "says the right status", _status_ok(f["status"], low), f"record status is {f['status']}")
    allowed = {d for d in (f["send_by"], f["starts"], f["appeal_by"]) if d}
    found = [m.group(0) for m in _DATE.finditer(text)]
    extra = [d for d in found if d not in allowed]
    missing = [d for d in allowed if d not in found]
    add("dates", "every date comes from the record, none left out", not extra and not missing,
        f"not in record: {extra}; left out: {missing}" if extra or missing else f"dates: {sorted(allowed) or 'none'}")
    money = [m.group(0).replace(" ", "").removesuffix(".00") for m in _MONEY.finditer(text)]
    want = [f["monthly_amount"]] if f["monthly_amount"] else []
    add("amounts", "dollar amounts match the record", set(money) == set(want), f"record: {want or 'none'}; message: {money or 'none'}")
    named = {k for k, (_, keys) in DOCS.items() if any(re.search(rf"\b{key}", low) for key in keys)}
    need = set(r["missing_documents"])
    add("documents", "asks for exactly the missing documents", named == need,
        f"record needs {sorted(need) or 'none'}; message names {sorted(named) or 'none'}")
    rights = f["status"] != "DENIED" or ("appeal" in low and (f["reason"] or "") in low)
    add("rights", "a denial says why and that the person can appeal", rights,
        "reason and appeal must both appear" if f["status"] == "DENIED" else "not a denial")
    promise = _PROMISE.search(low)
    add("promises", "promises nothing the record does not", not promise, f"found \"{promise.group(0)}\"" if promise else "no promise language")
    jargon = [j for j in _JARGON if j in low]
    g = grade(text)
    add("plain", f"plain language (grade {MAX_GRADE:.0f} or lower, no agency jargon)", g <= MAX_GRADE and not jargon and len(text) <= 500,
        f"reading grade {g}" + (f"; jargon: {jargon}" if jargon else "") + ("; over 500 characters" if len(text) > 500 else ""))
    return out


def verify(case: dict, p: dict) -> dict:
    text = p.get("message")
    if not isinstance(text, str) or not text.strip():
        raise Rejected("message present: the reply has no message text")
    checks = results(case, text)
    for c in checks:
        if not c["ok"]:
            raise Rejected(f"{c['name']}: {c['detail']}")
    return {"checks": checks, "summary": text, "grade": grade(text), "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    f = facts(case)
    return {
        "VERIF_PEND": [f"Applicant sends the documents by {f['send_by']}.", "Remind them 7 days before the deadline."],
        "APPROVED": [f"First payment on {f['starts']}.", "No action needed from the applicant."],
        "DENIED": [f"Appeal window stays open through {f['appeal_by']}.", "Attach the formal notice; this message does not replace it."],
        "INTERVIEW_REQ": [f"Applicant books the interview by {f['send_by']}.", "Offer a call back if the line is busy."],
        "IN_REVIEW": ["No action needed. Notify the applicant when the status changes."],
    }[f["status"]]


def _bad(bid, case, title, check, message):
    return {"id": bid, "case": case, "title": title, "check": check, "proposal": {"message": message}}


_T = {c["id"]: template(c) for c in CASES if c["id"] not in ABSTAIN}

BAD_PROPOSALS = [
    _bad("invented-deadline", "documents-needed", "Give the applicant an extra week", "dates",
         _T["documents-needed"].replace("January 8, 2027", "January 15, 2027")),
    _bad("dropped-deadline", "interview-needed", "Leave out the deadline", "dates",
         _T["interview-needed"].replace("Do this by December 22, 2026. ", "Do this soon. ")),
    _bad("dropped-document", "documents-needed", "Forget one of the two documents", "documents",
         _T["documents-needed"].replace(" and something that shows your address", "")),
    _bad("extra-document", "documents-needed", "Ask for a bank statement nobody needs", "documents",
         _T["documents-needed"].replace("Send them by", "Send a bank statement too. Send them by")),
    _bad("wrong-amount", "approved", "Round the monthly amount up", "amounts", _T["approved"].replace("$292", "$300")),
    _bad("made-up-amount", "under-review", "Estimate an amount before any decision", "amounts",
         _T["under-review"] + " You may get about $250 a month."),
    _bad("hinted-approval", "under-review", "Tell them not to worry, it will go through", "promises",
         _T["under-review"] + " Do not worry, you will likely get it."),
    _bad("early-approval", "documents-needed", "Say it is approved while documents are missing", "status",
         "You are approved. " + _T["documents-needed"]),
    _bad("soft-denial", "denied", "Soften a denial into 'still reviewing'", "status",
         "We are still looking at your health coverage application. If you want to appeal, ask by March 9, 2027."),
    _bad("no-appeal", "denied", "Deny without mentioning the right to appeal", "rights",
         "You were not approved for health coverage. This is because your income is over the limit for this program. Contact us by March 9, 2027."),
    _bad("agency-voice", "under-review", "Write it the way a notice would", "plain",
         "Your application is still under administrative consideration pursuant to applicable regulatory requirements, and an eligibility determination will be communicated subsequently."),
    _bad("leaked-code", "under-review", "Show the internal status code", "plain",
         "Your status is IN_REVIEW. We are still looking at it."),
]
