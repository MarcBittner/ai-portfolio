"""Invented clients, analysts and evidence. Dates are offsets from today so the sample never goes stale."""

from .library import CONTROLS

# fix-days per week each analyst can give to remediation; first_pass is the share of work papers passing review
ANALYSTS = {
    "amara": {"name": "Amara", "days_per_week": 3, "first_pass": 92},
    "ben": {"name": "Ben", "days_per_week": 3, "first_pass": 81},
    "chen": {"name": "Chen", "days_per_week": 3, "first_pass": 88},
    "dana": {"name": "Dana", "days_per_week": 3, "first_pass": 74},
}

AWS = {
    "mfa": "IAM: {n} console users without MFA",
    "access-review": "IAM Identity Center: no review recorded this quarter",
    "offboarding": "IAM: {n} active keys belong to leavers",
    "encrypt-rest": "S3 and RDS: {n} resources without KMS encryption",
    "logging": "CloudTrail: not enabled in {n} regions",
    "vuln": "Inspector: {n} critical findings past their due date",
}
GCP = {
    "mfa": "Cloud Identity: {n} users without 2-step verification",
    "access-review": "Cloud IAM: {n} owner roles never reviewed",
    "offboarding": "Service accounts: {n} keys belong to leavers",
    "encrypt-rest": "Cloud Storage: {n} buckets without customer-managed keys",
    "logging": "Cloud Logging: data access logs off in {n} projects",
    "vuln": "Security Command Center: {n} critical findings open",
}
AZURE = {
    "mfa": "Entra ID: {n} accounts excluded from Conditional Access MFA",
    "access-review": "Entra ID access review not completed",
    "offboarding": "Entra ID: {n} guest accounts for leavers",
    "encrypt-rest": "Defender for Cloud: {n} disks unencrypted",
    "logging": "Azure Monitor: diagnostics missing on {n} resources",
    "vuln": "Defender for Cloud: {n} high findings open",
}
CLOUDS = {"AWS": AWS, "GCP": GCP, "Azure": AZURE}

# id, name, frameworks, audit label, cloud, tool, analyst, days to audit, failing {control: count}, stale, missing
_CLIENTS = [
    ("harbor", "Harbor Payments", ["SOC 2", "PCI DSS"], "PCI DSS assessment + SOC 2 Type 2", "AWS", "Vanta", "dana", 30,
     {"mfa": 4, "logging": 2, "vuln": 7}, ["access-review"], ["vendor"]),
    ("cedar", "Cedar Health", ["SOC 2", "HIPAA"], "SOC 2 Type 2 + HIPAA", "Azure", "Drata", "dana", 50,
     {"encrypt-rest": 3, "offboarding": 2}, ["restore"], ["risk"]),
    ("quill", "Quill Analytics", ["ISO 27001"], "ISO 27001 stage 2", "GCP", "Secureframe", "ben", 45,
     {"logging": 3}, ["ir-test"], ["vendor"]),
    ("lumen", "Lumen Freight", ["SOC 2"], "SOC 2 Type 1", "AWS", "Drata", "chen", 26,
     {"mfa": 1}, [], ["policy"]),
    ("orchid", "Orchid People", ["SOC 2", "ISO 27001"], "ISO 27001 surveillance + SOC 2 Type 2", "AWS", "Vanta",
     "amara", 75, {}, ["access-review"], []),
    ("basalt", "Basalt Labs", ["SOC 2"], "SOC 2 Type 1", "GCP", "Vanta", "amara", 90,
     {"vuln": 2}, [], ["training", "restore"]),
]

ESCALATIONS = {
    "harbor": {"days_open": 6, "text": "Chief executive says a sales contract depends on the PCI DSS date."},
    "cedar": {"days_open": 2, "text": "Head of engineering disputes the disk encryption finding."},
}


def build() -> list[dict]:
    clients = []
    for cid, name, frameworks, audit, cloud, tool, analyst, days, failing, stale, missing in _CLIENTS:
        evidence = {}
        for key, c in CONTROLS.items():
            if not any(f in c["clauses"] for f in frameworks):
                continue
            source = tool if key in CLOUDS[cloud] else "Uploaded by analyst"
            row = {"passed": True, "age_days": min(9, c["fresh_days"]), "source": source, "detail": "Check passed"}
            if key in failing:
                text = CLOUDS[cloud].get(key, "{n} items failed the check")
                row.update(passed=False, detail=text.format(n=failing[key]))
            elif key in stale:
                row.update(age_days=c["fresh_days"] + 21, detail="Passed last time, now out of date")
            elif key in missing:
                row.update(passed=None, age_days=None, detail="Nothing collected yet")
            evidence[key] = row
        clients.append({"id": cid, "name": name, "frameworks": frameworks, "audit": audit, "cloud": cloud,
                        "tool": tool, "analyst": analyst, "days_to_audit": days, "evidence": evidence,
                        "escalation": dict(ESCALATIONS[cid]) if cid in ESCALATIONS else None, "signed_off": False})
    return clients
