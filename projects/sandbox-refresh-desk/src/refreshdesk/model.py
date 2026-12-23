"""Invented data for a county health department case system. No real people or systems."""

SANDBOXES = {"dev": "Development sandbox", "staging": "Staging sandbox"}
ENVS = {**SANDBOXES, "production": "Production"}

CHANGE = {
    "id": "CS-214",
    "title": "Add exposure date to case intake",
    "author": "R. Okafor",
    "field": "Exposure_Date__c",
    "items": ["flow", "permset"],
}
APPROVERS = ["R. Okafor", "D. Alvarez", "M. Chen"]

# key -> (label, kind, value on the main branch)
COMPONENTS = {
    "permset": ("Permission set: Case Investigator", "Salesforce", "Case, Contact, Lab_Result__c"),
    "flow": ("Flow: Exposure follow-up", "Salesforce", "version 7"),
    "rule": ("Validation rule: Onset date", "Salesforce", "Onset date required when status is Confirmed"),
    "bucket": ("Lab file bucket encryption", "AWS", "KMS key, public access blocked"),
    "logs": ("Audit log retention", "AWS", "2190 days"),
}
CANDIDATE = {"permset": "Case, Contact, Lab_Result__c, Exposure_Date__c", "flow": "version 8"}

# Settings that must differ between environments, so they are never counted as drift.
SETTINGS = {
    "production": {"lab_feed": "https://labfeed.example.org/elr", "outbound": "on"},
    "sandbox": {"lab_feed": "https://labfeed-test.example.org/elr", "outbound": "off"},
}

CASES = [
    {"id": "C-10482", "name": "Teresa Vaughn", "dob": "1984-03-17", "phone": "312-448-0192",
     "condition": "Pertussis", "status": "Confirmed"},
    {"id": "C-10491", "name": "Marcus Bell", "dob": "1997-11-02", "phone": "312-906-7741",
     "condition": "Salmonellosis", "status": "Probable"},
    {"id": "C-10507", "name": "Priya Raman", "dob": "1969-07-29", "phone": "847-221-5530",
     "condition": "Measles contact", "status": "Under follow-up"},
    {"id": "C-10513", "name": "Daniel Ortiz", "dob": "2015-01-08", "phone": "224-310-6628",
     "condition": "Shigellosis", "status": "Confirmed"},
]


def _user(uid, name, role, **extra):
    base = {"id": uid, "name": name, "role": role, "tester": True, "email_valid": True, "frozen": False,
            "permset": True, "ip_allowed": True, "asked_for": ""}
    base.update(extra)
    return base


def production_users():
    return [
        _user("u1", "Nurse investigator (J. Park)", "Investigator"),
        _user("u2", "Epidemiologist (S. Idowu)", "Epidemiologist", tester=False),
        _user("u3", "Contract developer (L. Novak)", "Developer", ip_allowed=False, permset=False,
              asked_for="System Administrator"),
        _user("u4", "Data clerk (A. Reyes)", "Intake", frozen=True),
        _user("u5", "Supervisor (M. Chen)", "Supervisor"),
    ]
