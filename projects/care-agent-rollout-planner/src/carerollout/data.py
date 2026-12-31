"""A made-up clinic group. No real organisation, person or patient."""

ORG = "Alder Fork Clinics (made up)"

SYSTEMS = [
    {"id": "ehr", "name": "Electronic health record", "how": "FHIR API", "api": True, "phi": True, "baa": True},
    {"id": "hl7", "name": "Lab result feed", "how": "HL7 v2", "api": True, "phi": True, "baa": True},
    {"id": "payer", "name": "Payer web portal", "how": "screens only", "api": False, "phi": True, "baa": True},
    {"id": "claims", "name": "Claims clearinghouse", "how": "REST API", "api": True, "phi": True, "baa": True},
    {"id": "chat", "name": "Office chat and mail", "how": "REST API, webhooks", "api": True, "phi": True,
     "baa": False},
    {"id": "hr", "name": "Staff directory and policies", "how": "REST API", "api": True, "phi": False, "baa": False},
]

PROCESSES = [
    {"id": "eligibility", "name": "Check coverage before a visit", "team": "Front desk", "cases": 3200,
     "minutes": 7, "share": 0.85, "review_minutes": 0.5, "systems": ["ehr", "claims"], "writes": False},
    {"id": "priorauth", "name": "Chase prior authorisation status", "team": "Referrals", "cases": 900,
     "minutes": 18, "share": 0.8, "review_minutes": 2, "systems": ["ehr", "payer"], "writes": True},
    {"id": "denials", "name": "Sort denied claims and draft appeals", "team": "Billing", "cases": 450,
     "minutes": 25, "share": 0.6, "review_minutes": 6, "systems": ["claims", "ehr"], "writes": True},
    {"id": "labs", "name": "Route new lab results to the right queue", "team": "Nursing", "cases": 2600,
     "minutes": 3, "share": 0.7, "review_minutes": 1, "systems": ["hl7", "ehr"], "writes": True},
    {"id": "reminders", "name": "Answer scheduling messages", "team": "Front desk", "cases": 2100,
     "minutes": 5, "share": 0.6, "review_minutes": 1, "systems": ["chat", "ehr"], "writes": True},
    {"id": "policy", "name": "Answer staff questions on policy", "team": "People", "cases": 300,
     "minutes": 10, "share": 0.7, "review_minutes": 0, "systems": ["hr"], "writes": False},
]

# Coverage checks an agent answered in a made-up trial week: (case, what the agent said, what the record says).
SAMPLE = [
    ("E-101", "active", "active"), ("E-102", "active", "active"), ("E-103", "inactive", "inactive"),
    ("E-104", "active", "active"), ("E-105", "active", "active"), ("E-106", "active", "inactive"),
    ("E-107", "active", "active"), ("E-108", "needs referral", "needs referral"), ("E-109", "active", "active"),
    ("E-110", "active", "active"), ("E-111", "inactive", "inactive"), ("E-112", "active", "active"),
    ("E-113", "active", "active"), ("E-114", "active", "needs referral"), ("E-115", "active", "active"),
    ("E-116", "active", "active"), ("E-117", "inactive", "inactive"), ("E-118", "active", "active"),
    ("E-119", "active", "active"), ("E-120", "active", "active"),
]
