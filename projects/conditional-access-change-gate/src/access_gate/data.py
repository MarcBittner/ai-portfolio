"""An invented clinic network. No real tenant, person or sign-in record."""

SITES = ("Northside clinic", "Harbor clinic", "Street outreach", "Billing center", "IT")
TRUSTED = {"Clinic network", "IT office"}

# (count, id prefix, display, groups, site, device, location, strongest method, client)
_COHORTS = [
    (9, "clin", "Clinician", ["all-staff", "clinical"], "Northside clinic",
     "Managed laptop", "Clinic network", "authenticator", "modern"),
    (5, "nurse", "Nurse on a shared workstation", ["all-staff", "clinical"], "Harbor clinic",
     "Shared workstation", "Clinic network", "authenticator", "modern"),
    (4, "outreach", "Outreach clinician", ["all-staff", "clinical"], "Street outreach",
     "Unenrolled tablet", "Mobile network", "sms", "modern"),
    (6, "bill", "Billing specialist", ["all-staff", "billing"], "Billing center",
     "Managed laptop", "Billing office abroad", "authenticator", "modern"),
    (3, "fax", "Front desk, old mail client", ["all-staff", "front-desk"], "Harbor clinic",
     "Managed laptop", "Clinic network", "authenticator", "legacy"),
    (4, "affil", "Joined with an acquired practice", ["all-staff", "affiliate"], "Northside clinic",
     "Unknown", "Outside network", "none", "modern"),
    (3, "eng", "IT engineer", ["all-staff", "it-engineers", "admins"], "IT",
     "Managed laptop", "IT office", "security key", "modern"),
    (1, "eng-contract", "IT contractor", ["all-staff", "it-engineers", "admins"], "IT",
     "Managed laptop", "Outside network", "authenticator", "modern"),
]

_SERVICE = [
    ("svc-lab-results", "Lab results sync (unattended)", "Unmanaged server", "Data center", "legacy"),
    ("svc-scheduling", "Scheduling export (unattended)", "Unmanaged server", "Data center", "modern"),
]


def accounts() -> list[dict]:
    out = []
    for count, prefix, display, groups, site, device, location, method, client in _COHORTS:
        for n in range(1, count + 1):
            out.append({"id": f"{prefix}{n:02d}", "name": display, "kind": "person", "groups": groups,
                        "site": site, "device": device, "location": location, "method": method, "client": client})
    for uid, name, device, location, client in _SERVICE:
        out.append({"id": uid, "name": name, "kind": "workload", "groups": ["all-staff", "service-accounts"],
                    "site": "IT", "device": device, "location": location, "method": "none", "client": client})
    for n in (1, 2):
        out.append({"id": f"breakglass{n}", "name": "Emergency access account", "kind": "emergency",
                    "groups": ["all-staff", "admins", "emergency-access"], "site": "IT", "device": "Unknown",
                    "location": "Outside network", "method": "security key" if n == 1 else "none", "client": "modern"})
    return out


ROLES = {
    "Intune Administrator": 8,
    "User Administrator": 8,
    "Conditional Access Administrator": 4,
    "Global Administrator": 2,
}
ELIGIBLE = {
    "eng01": ["Intune Administrator", "Conditional Access Administrator"],
    "eng02": ["User Administrator", "Global Administrator"],
    "eng03": ["Conditional Access Administrator", "Global Administrator"],
    "eng-contract01": ["Intune Administrator"],
}
STANDING = {"breakglass1": "Global Administrator", "breakglass2": "Global Administrator",
            "eng-contract01": "Global Administrator"}

HR_EVENTS = [
    {"id": "hr-1", "type": "joiner", "user": "affil05", "detail": "Physician joining with an acquired practice",
     "groups": ["all-staff", "clinical", "affiliate"]},
    {"id": "hr-2", "type": "mover", "user": "nurse02", "detail": "Nurse moving to the billing center",
     "add": ["billing"], "remove": ["clinical"]},
    {"id": "hr-3", "type": "leaver", "user": "bill04", "detail": "Billing specialist leaving today",
     "groups": ["all-staff", "billing"]},
]
