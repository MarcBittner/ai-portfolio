"""Three fictional engagements. Every name, number and policy here is invented."""
from __future__ import annotations

from typing import Any


def _doc(did, title, rev, effective, status, sections):
    return {"id": did, "title": title, "revision": rev, "effective": effective, "status": status,
            "sections": [{"id": f"{did}.{i}", "heading": h, "text": t} for i, (h, t) in enumerate(sections, 1)]}


HARBOR = {
    "id": "harbor", "name": "Harbor Valley Health: prior authorization",
    "sector": "healthcare",
    "tagline": "A regional health system wants staff to ask the prior-authorization policy questions and get cited answers.",
    "docs": [
        _doc("PA", "Prior Authorization Policy", "4", "2026-03-01", "current", [
            ("Scope", "This policy applies to outpatient imaging, specialty drugs and elective surgery."),
            ("Standard requests",
             "Standard prior authorization requests must receive a decision within 5 business days. "
             "A request is complete when the clinical notes and the ordering provider's NPI are attached."),
            ("Urgent requests",
             "Urgent prior authorization requests must receive a decision within 72 hours. "
             "A physician must certify the urgency in writing."),
            ("Imaging",
             "Advanced imaging (MRI and CT) above $1,500 requires review by the medical director. "
             "Imaging orders below $1,500 are approved by the nurse reviewer."),
            ("Appeals",
             "A member may file an appeal within 60 calendar days of a denial. "
             "Expedited appeals are decided within 24 hours."),
        ]),
        _doc("RX", "Specialty Drug Addendum", "2", "2026-04-15", "current", [
            ("Step therapy", "Specialty drugs require a documented trial of at least 30 days before approval."),
            ("Renewals and limits",
             "Renewals for specialty drugs are decided within 3 business days. "
             "Prescriptions above $10,000 per month require approval by the pharmacy director."),
        ]),
    ],
    "glossary": {"rush": "urgent", "emergency": "urgent", "scan": "imaging", "ct": "imaging mri",
                 "sign": "approval review approved", "off": "approval review approved"},
    "sme": [
        {"q": "My patient needs a rush decision on an authorization. How long until we hear back?",
         "kind": "duration", "answer": "72 hours", "source": "PA.3"},
        {"q": "Who has to sign off on a $2,000 CT scan?", "kind": "approver", "answer": "medical director", "source": "PA.4"},
        {"q": "How quickly are specialty drug renewals decided?", "kind": "duration", "answer": "3 business days", "source": "RX.2"},
    ],
    "unanswerable": [
        "What is the copay for a specialist visit?",
        "Which hospitals are in the preferred network?",
    ],
}

COUNTY = {
    "id": "county", "name": "Cedar County: benefits eligibility",
    "sector": "government",
    "tagline": "A county human-services office wants caseworkers to check eligibility rules without paging through the handbook.",
    "docs": [
        _doc("HB", "Benefits Eligibility Handbook", "7", "2026-01-10", "current", [
            ("Intake",
             "Applications must be acknowledged within 2 business days. "
             "Applicants must provide proof of residency and proof of income."),
            ("Income limits",
             "Household income must be at or below 130% of the federal poverty level for food assistance. "
             "Households with an elderly member may have income up to 165% of the federal poverty level."),
            ("Timelines",
             "Standard applications must be decided within 30 calendar days. "
             "Expedited applications must be decided within 7 calendar days. "
             "Expedited processing applies to households with less than $150 in monthly income."),
            ("Overpayments",
             "Overpayments above $500 require approval by the fraud unit supervisor before collection. "
             "Recipients may request a fair hearing within 90 calendar days of a notice."),
            ("Changes", "Changes in household income must be reported within 10 calendar days."),
        ]),
        _doc("QR", "Caseworker Quick Reference", "1", "2026-02-02", "current", [
            ("Deadlines", "Expedited applications must be decided within 7 calendar days of filing."),
        ]),
    ],
    "glossary": {"emergency": "expedited", "rush": "expedited", "urgent": "expedited",
                 "broke": "expedited", "nearly": "expedited", "appeal": "hearing",
                 "tell": "reported", "change": "changes", "sign": "approval", "off": "approval"},
    "sme": [
        {"q": "A family is nearly out of money. How many days do we have to decide?", "kind": "duration",
         "answer": "7 calendar days", "source": "HB.3"},
        {"q": "How long does a recipient have to ask for a hearing?", "kind": "duration",
         "answer": "90 calendar days", "source": "HB.4"},
        {"q": "Who signs off before we collect a $800 overpayment?", "kind": "approver",
         "answer": "fraud unit supervisor", "source": "HB.4"},
    ],
    "unanswerable": [
        "What is the maximum monthly benefit for a household of four?",
        "How long are case records retained after closure?",
    ],
}

LABS = {
    "id": "labs", "name": "Northfield Labs: specimen handling",
    "sector": "regulated lab",
    "tagline": "A clinical lab wants technicians to ask the SOP. Its index still holds the old revision, and two current documents disagree.",
    "docs": [
        _doc("SA", "Specimen Handling SOP", "C", "2025-01-06", "superseded", [
            ("Critical results", "Critical results must be phoned to the ordering provider within 60 minutes."),
            ("Recollection", "Haemolysed samples must be recollected within 48 hours."),
        ]),
        _doc("SB", "Specimen Handling SOP", "D", "2026-02-09", "current", [
            ("Critical results", "Critical results must be phoned to the ordering provider within 30 minutes."),
            ("Recollection", "Haemolysed samples must be recollected within 24 hours."),
            ("Storage", "Samples that cannot be tested within 4 hours must be refrigerated."),
        ]),
        _doc("QM", "Quality Manual", "9", "2026-03-20", "current", [
            ("Reporting", "Critical results must be reported to the ordering provider within 45 minutes."),
            ("Corrective actions", "Corrective actions must be closed within 30 calendar days. "
             "Calibration records must be reviewed by the quality manager every month."),
        ]),
    ],
    "glossary": {"panic": "critical", "call": "phoned reported", "resample": "recollected",
                 "redraw": "recollected", "hemolysed": "haemolysed", "sign": "reviewed", "off": "reviewed"},
    "sme": [
        {"q": "How fast must we call the doctor with a panic value?", "kind": "duration",
         "answer": "30 minutes", "source": "SB.1"},
        {"q": "How long do we have to redraw a hemolysed sample?", "kind": "duration",
         "answer": "24 hours", "source": "SB.2"},
        {"q": "Who reviews calibration records?", "kind": "approver", "answer": "quality manager", "source": "QM.2"},
    ],
    "unanswerable": [
        "What is the reference range for potassium?",
        "Which analyser model runs the glucose panel?",
    ],
}

CUSTOMERS: dict[str, dict[str, Any]] = {c["id"]: c for c in (HARBOR, COUNTY, LABS)}


def get_customer(cid: str) -> dict[str, Any]:
    return CUSTOMERS[cid]


def summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "sector": c["sector"], "tagline": c["tagline"],
            "documents": len(c["docs"]), "sections": sum(len(d["sections"]) for d in c["docs"]),
            "superseded": [d["id"] for d in c["docs"] if d["status"] == "superseded"]}
