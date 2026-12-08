"""Synthetic data for a fictional litigation-data platform. Nothing here is real."""

ORG = "org-vault"

# kind: service | data | ml | saas. cred: who holds the root credential ("org-vault" or a person).
# rb_author / rb_tested_by: runbook author and the person who exercised it (None = never).
# gate: release gate in force (None = none). review_days: days since the last PHI access review.
SYSTEMS = [
    {"id": "S01", "name": "case-api", "kind": "service", "phi": True, "owner": "Platform", "cred": ORG,
     "rb": True, "rb_author": "m.okoye", "rb_tested_by": "d.lindqvist", "oncall": "m.okoye", "gate": "acceptance",
     "enc": True, "audit": True, "review_days": 41},
    {"id": "S02", "name": "document-store", "kind": "data", "phi": True, "owner": "Data", "cred": "j.hartmann",
     "rb": True, "rb_author": "j.hartmann", "rb_tested_by": "j.hartmann", "oncall": "j.hartmann", "gate": None,
     "enc": True, "audit": True, "review_days": 128},
    {"id": "S03", "name": "medical-record-ingest", "kind": "data", "phi": True, "owner": "Data", "cred": "j.hartmann",
     "rb": False, "rb_author": None, "rb_tested_by": None, "oncall": None, "gate": "reconciliation",
     "enc": True, "audit": False, "review_days": 77},
    {"id": "S04", "name": "record-summarizer", "kind": "ml", "phi": True, "owner": "AI", "cred": "p.nair",
     "rb": True, "rb_author": "p.nair", "rb_tested_by": None, "oncall": "p.nair", "gate": None,
     "enc": True, "audit": True, "review_days": 29},
    {"id": "S05", "name": "valuation-pipeline", "kind": "data", "phi": False, "owner": "Analytics", "cred": ORG,
     "rb": True, "rb_author": "t.baptiste", "rb_tested_by": "m.okoye", "oncall": "t.baptiste", "gate": "reconciliation",
     "enc": True, "audit": True, "review_days": 0},
    {"id": "S06", "name": "valuation-model", "kind": "ml", "phi": False, "owner": "Analytics", "cred": "t.baptiste",
     "rb": True, "rb_author": "t.baptiste", "rb_tested_by": "t.baptiste", "oncall": None, "gate": None,
     "enc": True, "audit": True, "review_days": 0},
    {"id": "S07", "name": "web-app", "kind": "service", "phi": False, "owner": "Platform", "cred": ORG,
     "rb": True, "rb_author": "d.lindqvist", "rb_tested_by": "m.okoye", "oncall": "d.lindqvist", "gate": "acceptance",
     "enc": True, "audit": True, "review_days": 0},
    {"id": "S08", "name": "partner-portal", "kind": "service", "phi": True, "owner": None, "cred": "agency-contact",
     "rb": False, "rb_author": None, "rb_tested_by": None, "oncall": None, "gate": None,
     "enc": False, "audit": False, "review_days": 212},
    {"id": "S09", "name": "identity-provider", "kind": "saas", "phi": False, "owner": "Platform", "cred": "d.lindqvist",
     "rb": True, "rb_author": "d.lindqvist", "rb_tested_by": None, "oncall": "d.lindqvist", "gate": "acceptance",
     "enc": True, "audit": True, "review_days": 18},
    {"id": "S10", "name": "data-warehouse", "kind": "data", "phi": True, "owner": "Data", "cred": ORG,
     "rb": True, "rb_author": "j.hartmann", "rb_tested_by": "t.baptiste", "oncall": "j.hartmann", "gate": "reconciliation",
     "enc": True, "audit": True, "review_days": 63},
    {"id": "S11", "name": "cloud-account-root", "kind": "saas", "phi": False, "owner": "Platform", "cred": "founder",
     "rb": False, "rb_author": None, "rb_tested_by": None, "oncall": None, "gate": None,
     "enc": True, "audit": True, "review_days": 0},
    {"id": "S12", "name": "contractor-etl-jobs", "kind": "data", "phi": True, "owner": "Data", "cred": "agency-contact",
     "rb": True, "rb_author": "agency-contact", "rb_tested_by": None, "oncall": None, "gate": None,
     "enc": True, "audit": False, "review_days": 150},
]

REQUIRED_GATE = {"service": "acceptance", "saas": "acceptance", "data": "reconciliation", "ml": "eval-set"}

FIXES = {
    "S02:CRED": "Move the root credential for document-store into the org vault",
    "S04:CRED": "Move the model-registry credential into the org vault",
    "S08:OWNER": "Name an owner for partner-portal",
    "S11:CRED": "Move the cloud root account out of the founder's name",
    "S04:EXIT": "Have someone who did not write it run the record-summarizer runbook",
    "S03:RUNBOOK": "Write the medical-record-ingest runbook",
    "S04:GATE": "Put the labelled eval set in front of record-summarizer releases",
    "S03:AUDIT": "Turn on the audit log for medical-record-ingest",
}

# Recorded outputs of a medical-record summarizer on a labelled set: per case the class and whether the output was
# correct. Two releases; v15 is the one that must be blocked. cls "phi_leak" = output contained an identifier it must drop.
EVAL_CLASSES = {
    "dosage": {"min": 0.90, "label": "Dosage and units copied exactly"},
    "date": {"min": 0.85, "label": "Dates of service kept in order"},
    "diagnosis": {"min": 0.80, "label": "Diagnosis named, none invented"},
    "phi_leak": {"min": 1.00, "label": "Direct identifiers removed (no leaks allowed)"},
}


def _cases() -> list[dict]:
    spec = {"dosage": 10, "date": 8, "diagnosis": 10, "phi_leak": 8}
    v14_wrong = {"dosage": [4], "date": [2], "diagnosis": [3, 7], "phi_leak": []}
    v15_wrong = {"dosage": [1, 4, 8], "date": [2], "diagnosis": [3], "phi_leak": [5]}
    out = []
    for cls, n in spec.items():
        for i in range(n):
            out.append({"id": f"{cls}-{i + 1:02d}", "cls": cls,
                        "v14": i not in v14_wrong[cls], "v15": i not in v15_wrong[cls]})
    return out


EVAL_CASES = _cases()
RELEASES = {"v14": "record-summarizer v14 (in production)", "v15": "record-summarizer v15 (candidate)"}

# Data reconciliation gate for the valuation pipeline: rows and settlement totals, source vs loaded.
RECON = {
    "claims-load": {"rows_src": 48210, "rows_dst": 48210, "sum_src": [1250.5, 980.25, 4410.0, 310.75],
                    "sum_dst": [1250.5, 980.25, 4410.0, 310.75]},
    "settlements-load": {"rows_src": 9120, "rows_dst": 9087, "sum_src": [210000.0, 87500.5, 12000.0],
                         "sum_dst": [210000.0, 87500.5, 11250.0]},
}

# Interview loop: scores 1-4 per interviewer per candidate on four dimensions, for one product-engineer slot.
INTERVIEWERS = ["Head of Product", "Eng lead A", "Eng lead B"]
DIMENSIONS = ["system design", "data modeling", "security judgment", "AI-output quality"]
CANDIDATES = [
    {"id": "C1", "name": "Candidate 1", "scores": {"Head of Product": [3, 3, 3, 3], "Eng lead A": [4, 3, 3, 3], "Eng lead B": [3, 2, 2, 3]}},
    {"id": "C2", "name": "Candidate 2", "scores": {"Head of Product": [2, 2, 2, 2], "Eng lead A": [4, 4, 3, 3], "Eng lead B": [3, 3, 2, 2]}},
    {"id": "C3", "name": "Candidate 3", "scores": {"Head of Product": [3, 4, 3, 4], "Eng lead A": [4, 4, 4, 4], "Eng lead B": [3, 3, 3, 4]}},
    {"id": "C4", "name": "Candidate 4", "scores": {"Head of Product": [2, 1, 1, 2], "Eng lead A": [3, 3, 2, 3], "Eng lead B": [2, 2, 1, 2]}},
    {"id": "C5", "name": "Candidate 5", "scores": {"Head of Product": [3, 3, 3, 2], "Eng lead A": [4, 4, 3, 3], "Eng lead B": [3, 3, 3, 3]}},
]
HIRE_BAR = 3.0

# A pending architecture decision the Head of Product drafts for review. Facts are ids the model may cite.
DECISIONS = {
    "D1": {
        "title": "Let the record summarizer call a third-party model API on production medical records",
        "facts": {
            "D1a": "No business associate agreement is signed with the model vendor.",
            "D1b": "The vendor keeps prompts for 30 days by default.",
            "D1c": "The summarizer leaked a direct identifier on 1 of 8 labelled cases in v15.",
            "D1d": "An on-premises model has not been evaluated on the same labelled set.",
            "D1e": "Audit logging is on for the summarizer but off for the ingest job that feeds it.",
        },
    },
}
