"""Synthetic engagements. Process write-ups are prose; labelled message samples are generated
from seeded templates so every run and every test sees the same data."""
from __future__ import annotations

import random
from typing import Any

PROCESSES: dict[str, list[dict[str, Any]]] = {
    "ridgeway": [
        {"id": "ap_inbox", "name": "Supplier invoice inbox", "sampled": True, "text": (
            "Accounts payable receives about 1,200 supplier emails a week into one shared inbox. "
            "A clerk spends about 5 minutes on each message, reading it, finding the purchase order in the ERP and filing or chasing. "
            "Around 18% need rework because the PO number is missing or the message is a duplicate. "
            "The handling rules are written down in the AP policy. "
            "Two years of coded messages can be exported from the shared inbox. "
            "The ERP has an API for matching."),
         "truth": {"per_week": 1200, "minutes": 5, "error_pct": 18, "rules": True, "data": True, "api": True, "judgment": False, "regulated": False}},
        {"id": "rate_quotes", "name": "Rate quote requests", "sampled": False, "text": (
            "Sales receives roughly 300 rate quote requests a week. "
            "A coordinator spends about 25 minutes on each quote, because the price depends on judgement about lane, season and the customer relationship. "
            "About 12% are re-quoted. "
            "Nothing is written down, it comes from the coordinator's experience. "
            "There is no labelled history of accepted quotes. "
            "Quotes are keyed by hand into the TMS, which has no API."),
         "truth": {"per_week": 300, "minutes": 25, "error_pct": 12, "rules": False, "data": False, "api": False, "judgment": True, "regulated": False}},
        {"id": "customs", "name": "Customs filings", "sampled": False, "text": (
            "Customs brokers prepare about 450 customs filings a week and spend roughly 12 minutes on each filing. "
            "About 9% are returned by the authority for errors. "
            "The tariff rules are documented in the broker handbook. "
            "The filings are regulated and audited. "
            "Past filings can be exported from the customs system. "
            "The authority portal has no API, so filings are uploaded by hand."),
         "truth": {"per_week": 450, "minutes": 12, "error_pct": 9, "rules": True, "data": True, "api": False, "judgment": False, "regulated": True}},
        {"id": "driver_pay", "name": "Driver pay queries", "sampled": False, "text": (
            "Drivers raise about 160 pay queries a month. "
            "A payroll analyst spends about 20 minutes on each query. "
            "Around 5% are escalated. "
            "The pay rules are written down in the driver agreement. "
            "The payroll system has an API but past queries are only kept as free text on paper."),
         "truth": {"per_week": 37, "minutes": 20, "error_pct": 5, "rules": True, "data": False, "api": True, "judgment": False, "regulated": False}},
    ],
    "calder": [
        {"id": "referral_intake", "name": "Referral intake", "sampled": True, "text": (
            "The referral desk receives about 900 faxes and portal referrals a week. "
            "A coordinator spends about 6 minutes on each referral, reading it, checking it is complete and routing it. "
            "About 22% are incomplete and need a call back. "
            "The triage rules are written down in the intake protocol. "
            "Three years of routed referrals can be exported from the scheduling system. "
            "The scheduling system has an API. "
            "The referrals contain protected health information, so the work is regulated."),
         "truth": {"per_week": 900, "minutes": 6, "error_pct": 22, "rules": True, "data": True, "api": True, "judgment": False, "regulated": True}},
        {"id": "clinician_letters", "name": "Clinician letters", "sampled": False, "text": (
            "Clinicians write about 400 patient letters a week. "
            "Each letter takes about 20 minutes, and the wording depends on the clinician's judgement for each patient. "
            "About 10% are corrected after review. "
            "Nothing is written down beyond a few templates. "
            "There is no labelled history. "
            "The letters contain protected health information and are regulated."),
         "truth": {"per_week": 400, "minutes": 20, "error_pct": 10, "rules": False, "data": False, "api": False, "judgment": True, "regulated": True}},
        {"id": "reminders", "name": "Appointment reminders", "sampled": False, "text": (
            "Front desk staff send about 1,500 appointment reminders a week. "
            "Each takes about 1.5 minutes. "
            "Around 4% fail because the contact detail is wrong. "
            "The wording is documented in the reminder checklist. "
            "Past reminders can be exported from the scheduling system, which has an API."),
         "truth": {"per_week": 1500, "minutes": 1.5, "error_pct": 4, "rules": True, "data": True, "api": True, "judgment": False, "regulated": False}},
        {"id": "appeals", "name": "Prior-authorisation appeals", "sampled": False, "text": (
            "The appeals team handles about 120 appeals a week. "
            "Each appeal takes about 40 minutes and every case is decided case by case. "
            "About 30% are returned by the payer. "
            "There are no written rules and no labelled history. "
            "The appeals are regulated and audited."),
         "truth": {"per_week": 120, "minutes": 40, "error_pct": 30, "rules": False, "data": False, "api": False, "judgment": True, "regulated": True}},
    ],
    "pinecrest": [
        {"id": "claims_mail", "name": "Claims correspondence", "sampled": True, "text": (
            "The claims office receives about 1,500 messages a week from email, two supplier portals and scanned faxes. "
            "A handler spends about 4 minutes on each message, reading it and routing it to the right team. "
            "Around 15% are misrouted and sent back. "
            "The routing rules are written down in the claims handbook. "
            "Four years of routed messages can be exported from the claims workflow system. "
            "The workflow system has an API."),
         "truth": {"per_week": 1500, "minutes": 4, "error_pct": 15, "rules": True, "data": True, "api": True, "judgment": False, "regulated": False}},
        {"id": "adjudication_notes", "name": "Adjudication notes", "sampled": False, "text": (
            "Adjusters write about 600 adjudication notes a week. "
            "Each note takes about 15 minutes and depends on the adjuster's judgement. "
            "About 8% are corrected on audit. "
            "Nothing is written down beyond the claims handbook headings. "
            "There is no labelled history. "
            "The notes are regulated and audited."),
         "truth": {"per_week": 600, "minutes": 15, "error_pct": 8, "rules": False, "data": False, "api": False, "judgment": True, "regulated": True}},
        {"id": "renewal_letters", "name": "Policy renewal letters", "sampled": False, "text": (
            "Underwriting assistants prepare about 800 renewal letters a week at about 3 minutes on each letter. "
            "Around 6% contain a wrong figure. "
            "The letter rules are documented in the renewal playbook. "
            "There is no labelled history of corrected letters. "
            "The policy system has an API."),
         "truth": {"per_week": 800, "minutes": 3, "error_pct": 6, "rules": True, "data": False, "api": True, "judgment": False, "regulated": False}},
        {"id": "subrogation", "name": "Subrogation review", "sampled": False, "text": (
            "Specialists review about 90 subrogation files a week and spend about 50 minutes on each file. "
            "Every file is decided case by case from experience. "
            "About 20% are reopened. "
            "Nothing is written down and there is no labelled history."),
         "truth": {"per_week": 90, "minutes": 50, "error_pct": 20, "rules": False, "data": False, "api": False, "judgment": True, "regulated": False}},
    ],
}

NOTES: dict[str, list[dict[str, str]]] = {
    "ridgeway": [
        {"id": "N1", "text": "Finance lead: the shared inbox is the first thing I want fixed; month-end close slips because of it."},
        {"id": "N2", "text": "IT contact: the ERP matching API is stable; the shared inbox export is a CSV job we can run nightly."},
        {"id": "N3", "text": "Ops manager: duplicates are the part clerks hate most, they re-check invoices that were already paid."},
    ],
    "calder": [
        {"id": "N1", "text": "Practice manager: incomplete referrals are the main cause of call backs."},
        {"id": "N2", "text": "Privacy officer: no patient data may leave the clinic network until the privacy review is signed off."},
        {"id": "N3", "text": "Clinical lead: urgent referrals must always reach a person, never a queue."},
    ],
    "pinecrest": [
        {"id": "N1", "text": "Claims director: a new supplier portal went live in October and the routing team says the queue got worse after that."},
        {"id": "N2", "text": "Handler: fraud tips and complaints must always go to a person."},
        {"id": "N3", "text": "IT contact: we can export four years of routed messages, tagged with the source channel."},
    ],
}

CLASSES: dict[str, dict[str, bool]] = {
    "ridgeway": {"match_invoice": True, "chase_po": True, "duplicate": True, "statement": True, "dispute": False},
    "calder": {"routine": True, "incomplete": True, "wrong_specialty": True, "records_request": True, "urgent": False},
    "pinecrest": {"new_claim": True, "add_documents": True, "status_request": True, "complaint": False, "fraud_tip": False},
}

ROUTES: dict[str, dict[str, str]] = {
    "ridgeway": {"match_invoice": "ERP matching queue", "chase_po": "templated chase to supplier", "duplicate": "file as duplicate",
                 "statement": "month-end folder", "dispute": "AP analyst (human)"},
    "calder": {"routine": "scheduling queue", "incomplete": "call-back template", "wrong_specialty": "redirect letter",
               "records_request": "records team", "urgent": "triage nurse (human)"},
    "pinecrest": {"new_claim": "claim set-up queue", "add_documents": "attach to open claim", "status_request": "status reply template",
                  "complaint": "complaints officer (human)", "fraud_tip": "special investigations (human)"},
}

SOURCES: dict[str, dict[str, dict[str, float]]] = {
    "ridgeway": {"train": {"email": .6, "portal": .25, "scanned_pdf": .15}, "holdout": {"email": .6, "portal": .25, "scanned_pdf": .15}},
    "calder": {"train": {"fax_ocr": .5, "portal": .35, "phone_note": .15}, "holdout": {"fax_ocr": .5, "portal": .35, "phone_note": .15}},
    "pinecrest": {"train": {"email": .5, "portal_v1": .3, "fax_ocr": .2},
                  "holdout": {"email": .4, "portal_v1": .2, "fax_ocr": .15, "portal_v2": .25}},
}

CLASS_PRIOR: dict[str, dict[str, float]] = {
    "ridgeway": {"match_invoice": .38, "chase_po": .2, "duplicate": .17, "statement": .1, "dispute": .15},
    "calder": {"routine": .4, "incomplete": .22, "wrong_specialty": .12, "records_request": .12, "urgent": .14},
    "pinecrest": {"new_claim": .3, "add_documents": .25, "status_request": .2, "complaint": .13, "fraud_tip": .12},
}

T = {
    "ridgeway": {
        "match_invoice": ["Invoice {inv} for PO {po} attached. Total {amt}, payment terms net {d}.",
                          "Please find invoice {inv} against purchase order {po}, amount {amt}.",
                          "Attached is our invoice {inv} (PO {po}) for {amt} due in {d} days."],
        "chase_po": ["Invoice {inv} attached for {mon} haulage. Total {amt}.",
                     "Please process invoice {inv}, {amt}, for the {mon} work.",
                     "Here is our invoice {inv} for {amt}, payment terms net {d}."],
        "duplicate": ["Resending invoice {inv} (PO {po}) as we have not seen payment, second copy attached.",
                      "Duplicate copy of invoice {inv} sent again at your request.",
                      "Re-sent: invoice {inv} for PO {po}, original sent earlier this month."],
        "statement": ["Statement of account for {mon}: balance {amt}, {n} open items.",
                      "Monthly statement attached, outstanding balance {amt}.",
                      "Account statement {mon}, {n} items open, please reconcile."],
        "dispute": ["We dispute the rate on invoice {inv}: quoted {amt} but billed higher, please review.",
                    "The quantity on PO {po} was {n} pallets but invoice {inv} bills more, please call.",
                    "Invoice {inv} price differs from the agreed rate, we will not pay until corrected."],
    },
    "calder": {
        "routine": ["Referral for {spec} review, patient {age} years, stable symptoms, insurance details attached.",
                    "Please see patient for {spec} consultation, referral form complete, no urgency.",
                    "Routine {spec} referral, history and medication list enclosed."],
        "incomplete": ["Referral for {spec} but the date of birth and insurance number are missing.",
                       "Referral to {spec}, no contact number given and the form is unsigned.",
                       "Please see patient for {spec}, history page missing from the fax."],
        "wrong_specialty": ["Referral sent to {spec} but the complaint is a {other} problem, please redirect.",
                            "This patient needs {other}, not {spec}, please forward.",
                            "Misdirected to {spec}, referral is for {other}."],
        "records_request": ["Request for copies of the patient's records, signed release enclosed.",
                            "Please send the records for {age} year old patient to the new practice.",
                            "Records request from the insurer, authorisation form attached."],
        "urgent": ["Urgent {spec} referral, patient has worsening symptoms, please see within 48 hours.",
                   "Same day review needed, {spec}, severe pain reported.",
                   "Urgent: suspected serious condition, {spec} assessment as soon as possible."],
    },
    "pinecrest": {
        "new_claim": ["New claim for {kind} damage on {date}, policy {pol}, photos attached.",
                      "I would like to report a loss, {kind} damage on {date}, policy {pol}.",
                      "Notice of claim, {kind} incident on {date}, please open a file."],
        "add_documents": ["Attaching the repair estimate for claim {clm}, as requested.",
                          "Further documents for claim {clm}: invoices and the police report.",
                          "Please add the enclosed receipts to claim {clm}."],
        "status_request": ["What is the status of claim {clm}? It has been {n} weeks.",
                           "Could you update me on claim {clm}, I have not heard back.",
                           "Please confirm when claim {clm} will be settled."],
        "complaint": ["I am unhappy with how claim {clm} was handled and want to complain.",
                      "Formal complaint about the delay on claim {clm}, I expect a call from a manager.",
                      "This is the third time I chase claim {clm}, I will go to the ombudsman."],
        "fraud_tip": ["Tip: the {kind} damage on a recent claim looks staged, I know the people involved.",
                      "I want to report a suspected false claim, the policyholder admitted it was not an accident.",
                      "Anonymous tip about a claim that seems fraudulent, details inside."],
    },
}
CONFUSERS = {
    "ridgeway": [("dispute", "match_invoice", "Invoice {inv} for PO {po} attached. Total {amt}. Note the rate is not what was quoted."),
                 ("match_invoice", "duplicate", "Invoice {inv} for PO {po} attached again with the corrected total {amt}.")],
    "calder": [("urgent", "routine", "Referral for {spec} review, patient {age} years, symptoms have changed recently, form complete."),
               ("incomplete", "routine", "Referral for {spec} review, patient {age} years, insurance details to follow.")],
    "pinecrest": [("complaint", "status_request", "Could you update me on claim {clm}, I am not happy with the delay."),
                  ("fraud_tip", "new_claim", "New claim for {kind} damage on {date}, policy {pol}, the other party seems to know the adjuster.")],
}
V2_CODE_POOL = ["qkz", "vlm", "trw", "bnj", "zdp"]


def _fill(tpl: str, r: random.Random) -> str:
    return tpl.format(
        inv=f"INV-{r.randint(10000, 99999)}", po=f"PO-{r.randint(10000, 99999)}", amt=f"{r.randint(200, 9000)}.{r.randint(0, 99):02d}",
        d=r.choice([14, 30, 45]), mon=r.choice(["March", "June", "September", "November"]), n=r.randint(2, 9),
        spec=r.choice(["cardiology", "dermatology", "orthopaedics", "neurology"]), other=r.choice(["ENT", "urology", "oncology"]),
        age=r.randint(18, 90), kind=r.choice(["water", "fire", "storm", "theft"]), date=f"{r.randint(1, 28)}/{r.randint(1, 12)}",
        pol=f"P{r.randint(100000, 999999)}", clm=f"C{r.randint(100000, 999999)}")


def _ocr(text: str, r: random.Random) -> str:
    out = []
    for w in text.split():
        if len(w) > 4 and r.random() < .22:
            i = r.randrange(1, len(w) - 1)
            w = w[:i] + r.choice("0l1|") + w[i + 1:]
        out.append(w)
    return " ".join(out)


def _render(cid: str, src: str, label: str, body: str, r: random.Random) -> str:
    if src == "email":
        return f"Subject: {label.split('_')[0].title()} item\n{body}"
    if src in ("portal", "portal_v1"):
        return f"[portal] {body}"
    if src == "phone_note":
        return f"Phone note: caller said: {body.lower()}"
    if src in ("scanned_pdf", "fax_ocr"):
        return _ocr(body, r)
    if src == "portal_v2":
        code = V2_CODE_POOL[list(CLASSES[cid]).index(label)]
        return f"REF {r.randint(10000, 99999)} CLS {code} AMT {r.randint(100, 9999)} FLG {r.choice(['N', 'Y'])}"
    return body


def make_samples(cid: str, split: str, n: int) -> list[dict[str, str]]:
    r = random.Random(f"{cid}/{split}")
    prior = CLASS_PRIOR[cid]
    srcs = SOURCES[cid]["holdout" if split in ("holdout", "fixbatch") else "train"]
    if split == "fixbatch":
        srcs = {"portal_v2": 1.0}
    out = []
    for _ in range(n):
        src = r.choices(list(srcs), list(srcs.values()))[0]
        label = r.choices(list(prior), list(prior.values()))[0]
        conf = [c for c in CONFUSERS[cid] if c[0] == label]
        if conf and r.random() < .15 and src != "portal_v2":
            tpl = conf[0][2]
        else:
            tpl = r.choice(T[cid][label])
        out.append({"source": src, "label": label, "text": _render(cid, src, label, _fill(tpl, r), r)})
    return out


SIZES = {"train": 360, "holdout": 240, "fixbatch": 40}
_cache: dict[tuple[str, str], list[dict[str, str]]] = {}


def samples(cid: str, split: str) -> list[dict[str, str]]:
    if (cid, split) not in _cache:
        _cache[(cid, split)] = make_samples(cid, split, SIZES[split])
    return _cache[(cid, split)]


CUSTOMERS = {
    "ridgeway": {"id": "ridgeway", "name": "Ridgeway Freight (fictional)", "sector": "freight forwarding",
                 "request": "Month-end close keeps slipping. Find where AI would help most."},
    "calder": {"id": "calder", "name": "Calder Health Network (fictional)", "sector": "outpatient clinics",
               "request": "Staff are drowning in paperwork. Where should we start?"},
    "pinecrest": {"id": "pinecrest", "name": "Pinecrest Mutual (fictional)", "sector": "property insurance",
                  "request": "Claims correspondence is slow and misrouted. Can AI fix it?"},
}


def get_customer(cid: str) -> dict[str, Any]:
    if cid not in CUSTOMERS:
        raise KeyError(cid)
    return {**CUSTOMERS[cid], "processes": PROCESSES[cid], "notes": NOTES[cid], "classes": CLASSES[cid], "routes": ROUTES[cid]}
