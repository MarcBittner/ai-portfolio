"""The written study specification. Study, sites, people and data are invented."""

STUDY = "AF-01: catheter pulsed field ablation for paroxysmal atrial fibrillation"
TODAY = "2026-06-30"

FORMS = {
    "dm": ("Demographics and consent", {"consent_date": "date", "age": "int", "sex": "text"}),
    "proc": ("Ablation procedure", {"proc_date": "date", "applications": "int", "veins_isolated": "int",
                                    "complication": "text", "complication_detail": "text"}),
    "fu": ("6 month follow-up", {"visit_date": "date", "af_recurrence": "text", "aad_use": "text", "aad_name": "text"}),
}

# id, kind, form, field, params, written rule
CHECKS = [
    {"id": "EC01", "kind": "range", "form": "dm", "field": "age", "lo": 18, "hi": 80,
     "text": "Age at consent is 18 to 80 years, both included."},
    {"id": "EC02", "kind": "not_before", "form": "proc", "field": "proc_date", "ref": ("dm", "consent_date"),
     "text": "The procedure is on or after the consent date. Same day is allowed."},
    {"id": "EC03", "kind": "range", "form": "proc", "field": "applications", "lo": 8, "hi": 64,
     "text": "Energy applications per procedure are 8 to 64, both included."},
    {"id": "EC04", "kind": "range", "form": "proc", "field": "veins_isolated", "lo": 0, "hi": 5,
     "text": "Pulmonary veins isolated is 0 to 5, both included."},
    {"id": "EC05", "kind": "required_if", "form": "proc", "field": "complication_detail",
     "when": ("complication", "Yes"), "text": "A complication answered Yes needs a written detail."},
    {"id": "EC06", "kind": "window", "form": "fu", "field": "visit_date", "ref": ("proc", "proc_date"),
     "lo": 150, "hi": 210, "text": "The 6 month visit is 150 to 210 days after the procedure, both included."},
    {"id": "EC07", "kind": "required", "form": "fu", "field": "af_recurrence",
     "text": "AF recurrence is answered at the 6 month visit."},
    {"id": "EC08", "kind": "required_if", "form": "fu", "field": "aad_name", "when": ("aad_use", "Yes"),
     "text": "Antiarrhythmic drug use answered Yes needs the drug name."},
]

# The draft build disagrees with the written rule in two places, as a first build can.
DRAFT_DEFECTS = {"EC02": {"strict": True}, "EC06": {"hi": 200}}

ENDPOINTS = [
    {"name": "Primary effectiveness: free of AF, flutter or tachycardia (30 seconds or more) at 6 months",
     "fields": ["fu.visit_date", "fu.af_recurrence"]},
    {"name": "Primary safety: procedure complications", "fields": ["proc.complication", "proc.complication_detail"]},
    {"name": "Procedural success: pulmonary veins isolated", "fields": ["proc.veins_isolated"]},
]

AMENDMENT = {
    "id": "Protocol amendment 2",
    "text": ["The 6 month visit window widens to 150 to 240 days.",
             "Energy applications per procedure are now 12 to 64.",
             "New secondary endpoint: free of repeat ablation at 6 months."],
    "changes": {"EC06": {"hi": 240}, "EC03": {"lo": 12}},
    "new_field": ("fu", "repeat_ablation", "text"),
    "new_check": {"id": "EC09", "kind": "required", "form": "fu", "field": "repeat_ablation",
                  "text": "Repeat ablation is answered at the 6 month visit."},
    "new_endpoint": {"name": "Secondary: free of repeat ablation at 6 months", "fields": ["fu.repeat_ablation"]},
}

SITES = {"101": "Site 101", "102": "Site 102", "103": "Site 103"}

USERS = {
    "rivera": {"name": "R. Rivera", "role": "Site coordinator", "site": "101"},
    "okafor": {"name": "K. Okafor", "role": "Site coordinator", "site": "102"},
    "lindqvist": {"name": "E. Lindqvist", "role": "Site coordinator", "site": "103"},
    "dana": {"name": "D. Haddad", "role": "Data manager", "site": None},
    "cole": {"name": "J. Cole", "role": "CRA monitor", "site": None},
    "stat": {"name": "M. Sato", "role": "Biostatistician", "site": None},
}

ACTIONS = {
    "validate": "Change and sign off the database build",
    "answer": "Answer a query and correct data",
    "close": "Close a query",
    "load": "Load an external data file",
    "amend": "Apply a protocol amendment",
    "snapshot": "Take a snapshot and export",
}
ROLES = {
    "Data manager": ["validate", "close", "load", "amend", "snapshot"],
    "Site coordinator": ["answer"],
    "CRA monitor": [],
    "Biostatistician": [],
}

# subject, consent, age, sex, proc date, applications, veins, complication, detail, visit date, recurrence, aad, drug
SUBJECTS = [
    ("101-001", "2025-10-06", 61, "F", "2025-10-20", 32, 4, "No", "", "2026-04-20", "No", "No", ""),
    ("101-002", "2025-11-03", 54, "M", "2025-11-03", 40, 4, "No", "", "2026-05-04", "No", "No", ""),
    ("101-003", "2025-11-10", 83, "M", "2025-11-24", 28, 4, "No", "", "2026-05-26", "Yes", "Yes", "flecainide"),
    ("101-004", "2025-12-01", 47, "F", "2025-12-08", 36, 4, "Yes", "", "2026-06-08", "No", "No", ""),
    ("102-001", "2025-10-13", 69, "M", "2025-10-27", 10, 4, "No", "", "2026-05-22", "No", "No", ""),
    ("102-002", "2025-11-17", 58, "F", "2025-11-12", 44, 4, "No", "", "2026-05-18", "No", "No", ""),
    ("102-003", "2025-12-08", 72, "M", "2025-12-15", 70, 4, "No", "", "2026-06-15", "", "No", ""),
    ("103-001", "2025-10-20", 50, "F", "2025-11-05", 30, 4, "No", "", "2026-06-18", "No", "Yes", ""),
    ("103-002", "2025-11-24", 66, "M", "2025-12-02", 38, 5, "Yes", "Groin bruise, resolved", "2026-06-02",
     "No", "No", ""),
    ("103-003", "2025-12-15", 63, "F", "2025-12-22", 34, 4, "No", "", "2026-06-23", "No", "No", ""),
]

# Core laboratory ambulatory ECG file, delivered outside the study database.
LAB_FILE = """subject,recorded_on,longest_af_seconds
101-001,2026-04-21,0
101-002,2026-05-05,95
101-003,2026-05-27,410
102-001,2026-05-22,12
102-001,2026-05-22,12
102-002,18/05/2026,0
103-002,2026-06-03,48
104-007,2026-06-10,0
103-003,2026-06-24,none
"""
