"""Six rules, one made-up release, and the hand-written table that joins them."""

READ_ON = "2026-12-31"
TEXT_AS_OF = "2026-12-28"

ECFR45 = "https://www.ecfr.gov/current/title-45/section-"
ECFR21 = "https://www.ecfr.gov/current/title-21/section-"
ONC = "https://healthit.gov/test-method/"

RULES = {
    "export": {
        "cite": "45 CFR 170.315(b)(10)",
        "title": "Export of a patient's whole record",
        "file": "45-170.315.txt",
        "link": ECFR45 + "170.315",
        "quotes": [
            "(E) The publicly accessible hyperlink of the export's format must be included with the exported file(s).",
            "(iii) Documentation. The export format(s) used to support paragraphs (b)(10)(i) and (ii) of this section"
            " must be kept up-to-date.",
        ],
        "method": ("ONC's test method for this rule", ONC + "electronic-health-information-export"),
    },
    "epcs": {
        "cite": "21 CFR 1311.300(a)(2)",
        "title": "Audit of software that prescribes controlled drugs",
        "file": "21-1311.300.txt",
        "link": ECFR21 + "1311.300",
        "quotes": [
            "the application provider of an electronic prescription application or a pharmacy application must have a"
            " third-party audit of the application that determines that the application meets the requirements of this"
            " part at each of the following times:",
            "(2) Whenever a functionality related to controlled substance prescription requirements is altered or every"
            " two years, whichever occurs first.",
        ],
        "method": None,
    },
    "api": {
        "cite": "45 CFR 170.404(a)(2)(i)",
        "title": "Public documentation of the patient data interface",
        "file": "45-170.404.txt",
        "link": ECFR45 + "170.404",
        "quotes": [
            "A Certified API Developer must publish complete business and technical documentation, including the"
            " documentation described in paragraph (a)(2)(ii) of this section, via a publicly accessible hyperlink that"
            " allows any person to directly access the information without any preconditions or additional steps.",
        ],
        "method": ("ONC's test procedure for the interface itself, 170.315(g)(10)",
                   ONC + "standardized-api-for-patient-and-population-services-acb-atl/"),
    },
    "audit": {
        "cite": "45 CFR 170.315(d)(2)",
        "title": "Activity log that cannot be altered",
        "file": "45-170.315.txt",
        "link": ECFR45 + "170.315",
        "quotes": [
            "(A) Record actions related to electronic health information in accordance with the standard specified in"
            " § 170.210(e)(1);",
            "(iv) Audit log protection. Actions and statuses recorded in accordance with paragraph (d)(2)(i) of this"
            " section must not be capable of being changed, overwritten, or deleted by the technology.",
        ],
        "method": ("ONC's method for this rule is the developer's attestation",
                   ONC + "auditable-events-and-tamper-resistance"),
    },
    "safety": {
        "cite": "45 CFR 170.523(m)(2)",
        "title": "Quarterly record of updates to safety-reviewed screens",
        "file": "45-170.523.txt",
        "link": ECFR45 + "170.523",
        "quotes": [
            "(m) Adaptations and updates. On a quarterly basis each calendar year, obtain a record of:",
            "(2) All updates made to certified Health IT Modules affecting the capabilities in certification"
            " criteria to which the “safety-enhanced design” criteria apply;",
        ],
        "method": None,
        "also": "The sentence is addressed to the certification body, which collects the record from the developer."
                " Medication order entry, 170.315(a)(1), is one of the screens 170.315(g)(3) lists as safety-reviewed."
                " The rule does not forbid shipping first; holding the release until the entry is written is our gate.",
    },
    "newer": {
        "cite": "45 CFR 170.405(b)(8)",
        "title": "Moving to a newer version of a data standard",
        "file": "45-170.405.txt",
        "link": ECFR45 + "170.405",
        "quotes": [
            "(i) Provide advance notice to all affected customers and its ONC-ACB—",
            "(ii) Successfully demonstrate conformance with approved more recent versions of the standard(s) or"
            " implementation specification(s) included in each certification criterion under which the"
            " developer chooses to update its certified Health IT Module(s).",
        ],
        "method": None,
        "also": "ONC-ACB means the certification body ONC authorised.",
    },
}

# proof id -> (kind, what has to be there)
PROOFS = {
    "export-doc": ("document", "The public page describing the export format now lists the new field"),
    "export-test": ("test", "A passing export test: the file holds the new field (our gate)"),
    "epcs-audit": ("audit",
                   "A third-party audit or DEA-approved certification of the changed sign-in, with a passing result"),
    "api-doc": ("document", "The public interface documentation now describes the paging"),
    "api-test": ("test", "A passing run of the interface test on this build (our gate)"),
    "audit-test": ("test", "A passing test: chart views are still logged and entries cannot be changed (our gate)"),
    "safety-entry": ("record", "An entry in the quarterly update record for the certification body"),
    "newer-notice": ("notice", "Advance notice sent to affected customers and the certification body"),
    "newer-test": ("test", "A passing conformance test against the newer version"),
}

# The hand-written table: change -> rule (None: none of the six) and the proofs it needs.
CHANGES = [
    {"id": "field", "text": "A new field, preferred pharmacy, is stored and added to"
             " the file that exports a patient's whole record",
     "rule": "export", "proofs": ["export-doc", "export-test"]},
    {"id": "signin",
     "text": "Doctors sign prescriptions for opioids and other legally controlled drugs with a"
             " fingerprint, not a code from a small keyring device",
     "rule": "epcs", "proofs": ["epcs-audit"]},
    {"id": "paging", "text": "The connection that patients' phone apps use to read records"
             " now sends lab results 50 at a time",
     "rule": "api", "proofs": ["api-doc", "api-test"]},
    {"id": "colour", "text": "The appointment calendar gets a new colour", "rule": None, "proofs": []},
    {"id": "order", "text": "On the medication order screen, the drug and dose boxes swap places",
     "rule": "safety", "proofs": ["safety-entry"]},
    {"id": "log", "text": "The log of who opened which chart moves to a new storage service",
     "rule": "audit", "proofs": ["audit-test"]},
    {"id": "version", "text": "The patient data format moves to a newer version that ONC has approved",
     "rule": "newer", "proofs": ["newer-notice", "newer-test"]},
    {"id": "typo", "text": "A spelling mistake in the billing reminder text is fixed", "rule": None, "proofs": []},
]

# Attached on the first visit: everything except the audit of the new sign-in.
FIRST = sorted(p for p in PROOFS if p != "epcs-audit")


def check(removed=(), attached=None):
    """Ship or stop for the changes left in the release, given the proofs attached."""
    have = set(FIRST if attached is None else attached) & set(PROOFS)
    gone = set(removed)
    rows = []
    for n, change in enumerate(CHANGES, 1):
        missing = [p for p in change["proofs"] if p not in have]
        if change["id"] in gone:
            state = "removed"
        elif change["rule"] is None:
            state = "none"
        else:
            state = "hold" if missing else "ok"
        rows.append({"id": change["id"], "n": n, "text": change["text"], "rule": change["rule"], "state": state,
                     "proofs": [{"id": p, "kind": PROOFS[p][0], "text": PROOFS[p][1], "attached": p in have}
                                for p in change["proofs"]]})
    holding = [r["n"] for r in rows if r["state"] == "hold"]
    inside = sum(r["state"] != "removed" for r in rows)
    if not inside:
        verdict, why = "empty", "No change is left in the update, so there is nothing to ship."
    elif holding:
        verdict = "stop"
        which = ", ".join(str(n) for n in holding)
        are = "is" if len(holding) == 1 else "are"
        why = f"{len(holding)} of {inside} changes {are} missing something a rule needs: change {which}."
    else:
        verdict = "ship"
        ruled = sum(r["state"] == "ok" for r in rows)
        why = (f"All {inside} changes in the update are clear: {ruled} have what their rule needs,"
               f" {inside - ruled} touch none of the six rules.")
    return {"verdict": verdict, "why": why, "changes": rows}
