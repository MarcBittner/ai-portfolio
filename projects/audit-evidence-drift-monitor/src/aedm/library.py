"""Synthetic evidence snapshots and the control library. Everything here is fictional."""
from datetime import date

WEEKS = [date(2026, 11, 16), date(2026, 11, 23), date(2026, 11, 30), date(2026, 12, 7)]
EXPIRY_WINDOW = 14

CHANGES = {
    "CHG-418": {"title": "Terraform storage module v2 rollout", "team": "Platform", "merged": date(2026, 11, 17)},
    "CHG-431": {"title": "Repository transfer to the billing group", "team": "Billing engineering", "merged": date(2026, 11, 26)},
    "CHG-452": {"title": "Temporary debug access to the bastion", "team": "Infrastructure", "merged": date(2026, 12, 4)},
}

# id, title, collector, field, op, limit, aging (value grows with time), owner, source, maps, keywords, good, bad
CONTROLS = [
    dict(id="C01", title="Console users have MFA", collector="iam_users", field="mfa", op="eq", limit=True, owner="IT", source="automated",
         maps={"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.5"], "FedRAMP": ["IA-2"]}, kw=["mfa", "multi-factor", "authentication", "console"], good=True, bad=False),
    dict(id="C02", title="Access keys rotated within 90 days", collector="iam_keys", field="age_days", op="le", limit=90, aging=True, owner="Platform", source="automated",
         maps={"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.2"], "FedRAMP": ["IA-5"]}, kw=["access key", "keys", "rotation", "credential", "rotated"], good=30, bad=120),
    dict(id="C03", title="S3 buckets encrypted at rest", collector="s3", field="encrypted", op="eq", limit=True, owner="Platform", source="automated",
         maps={"SOC 2": ["CC6.7"], "ISO 27001": ["A.8.24"], "FedRAMP": ["SC-28"], "Privacy": ["GDPR Art. 32"]}, kw=["encrypt", "encrypted", "at rest", "s3", "bucket", "storage"], good=True, bad=False),
    dict(id="C04", title="S3 buckets block public access", collector="s3", field="public_block", op="eq", limit=True, owner="Platform", source="automated",
         maps={"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.3"], "FedRAMP": ["AC-3"]}, kw=["public", "s3", "bucket", "exposure", "internet"], good=True, bad=False),
    dict(id="C05", title="CloudTrail log validation on", collector="cloudtrail", field="validated", op="eq", limit=True, owner="Security", source="automated",
         maps={"SOC 2": ["CC7.2"], "ISO 27001": ["A.8.15"], "FedRAMP": ["AU-9"]}, kw=["cloudtrail", "audit log", "logging", "administrative activity", "log integrity", "monitoring"], good=True, bad=False),
    dict(id="C06", title="KMS key rotation enabled", collector="kms", field="rotation", op="eq", limit=True, owner="Security", source="automated",
         maps={"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.24"], "FedRAMP": ["SC-12"]}, kw=["kms", "key management", "key rotation", "cryptographic"], good=True, bad=False),
    dict(id="C07", title="No admin ports open to the internet", collector="sg", field="admin_open", op="eq", limit=False, owner="Infrastructure", source="automated",
         maps={"SOC 2": ["CC6.6"], "ISO 27001": ["A.8.20"], "FedRAMP": ["SC-7"]}, kw=["security group", "firewall", "network", "ssh", "admin port", "boundary"], good=False, bad=True),
    dict(id="C08", title="Production repos require review", collector="repos", field="reviews_required", op="ge", limit=1, owner="Engineering", source="automated",
         maps={"SOC 2": ["CC8.1"], "ISO 27001": ["A.8.32"], "FedRAMP": ["CM-3"]}, kw=["change management", "code change", "branch", "code review", "pull request", "github", "repository", "peer review"], good=2, bad=0),
    dict(id="C09", title="User access review within 100 days", collector="access_review", field="age_days", op="le", limit=100, aging=True, owner="IT", source="manual upload",
         maps={"SOC 2": ["CC6.2"], "ISO 27001": ["A.5.18"], "FedRAMP": ["AC-2"]}, kw=["access review", "user access", "recertification", "entitlement", "least privilege"], good=40, bad=130),
    dict(id="C10", title="Critical vulnerabilities fixed within 15 days", collector="vulns", field="open_days", op="le", limit=15, aging=True, owner="Security", source="automated",
         maps={"SOC 2": ["CC7.1"], "ISO 27001": ["A.8.8"], "FedRAMP": ["RA-5", "SI-2"]}, kw=["vulnerab", "patch", "remediation", "scan", "critical"], good=5, bad=30),
    dict(id="C11", title="Database backups kept 35 days", collector="rds", field="retention_days", op="ge", limit=35, owner="Platform", source="automated",
         maps={"SOC 2": ["A1.2"], "ISO 27001": ["A.8.13"], "FedRAMP": ["CP-9"]}, kw=["backup", "retention", "recovery", "database", "rds"], good=35, bad=7),
    dict(id="C12", title="Privacy requests closed within 30 days", collector="dsr", field="open_days", op="le", limit=30, aging=True, owner="Legal", source="manual upload",
         maps={"Privacy": ["GDPR Art. 12", "CCPA 1798.130"], "ISO 27001": ["ISO 27701 7.3"]}, kw=["privacy request", "data subject", "dsar", "gdpr", "ccpa", "deletion request", "privacy"], good=10, bad=60),
    dict(id="C13", title="Leavers disabled within 1 day", collector="offboarding", field="days_to_disable", op="le", limit=1, owner="IT", source="automated",
         maps={"SOC 2": ["CC6.2"], "ISO 27001": ["A.5.18"], "FedRAMP": ["PS-4"]}, kw=["offboard", "leaver", "termination", "deprovision", "disabled"], good=0, bad=5),
    dict(id="C14", title="Subprocessor review within 12 months", collector="subprocessors", field="age_days", op="le", limit=365, aging=True, owner="Legal", source="manual upload",
         maps={"Privacy": ["GDPR Art. 28"], "ISO 27001": ["ISO 27701 8.5"], "SOC 2": ["CC9.2"]}, kw=["subprocessor", "vendor", "third party", "supplier", "dpa"], good=100, bad=500),
]
FRAMEWORKS = ["SOC 2", "ISO 27001", "FedRAMP", "Privacy"]


def snapshot(w: int) -> dict[str, list[dict]]:
    """Evidence collected on WEEKS[w]. Aging fields advance a week at a time."""
    t = 7 * w
    s3 = [{"name": n, "encrypted": True, "public_block": True} for n in
          ("app-assets", "customer-uploads", "billing-exports", "ml-features", "logs-archive", "backups-cold", "static-site", "reports")]
    if w >= 1:
        s3 += [{"name": "exports-eu-1", "encrypted": False, "public_block": True, "change": "CHG-418"},
               {"name": "exports-eu-2", "encrypted": False, "public_block": False, "change": "CHG-418"},
               {"name": "audit-archive-2", "encrypted": False, "public_block": True, "change": "CHG-418"}]
    if w >= 2:
        for b in s3:
            if b["name"] in ("exports-eu-1", "exports-eu-2"):
                b["encrypted"], b["public_block"] = True, True
    users = [{"name": n, "mfa": True} for n in ("a.rivera", "b.okafor", "c.nguyen", "d.petrov", "e.silva", "f.larsen", "g.haddad", "h.tanaka")]
    keys = [{"name": "ci-deploy", "owner": "ci", "age_days": 74 + t},
            {"name": "etl-reader", "owner": "data", "age_days": 22 + t},
            {"name": "contractor-key", "owner": "c.alvarez", "age_days": 62 + t}]
    sg = [{"name": n, "admin_open": False} for n in ("sg-web", "sg-api", "sg-db", "sg-bastion")]
    if w >= 3:
        sg.append({"name": "sg-bastion-tmp", "admin_open": True, "change": "CHG-452"})
    repos = [{"name": n, "reviews_required": 2} for n in ("api-gateway", "web-app", "ml-service", "infra-live")]
    repos.append({"name": "billing-service", "reviews_required": 0 if w >= 2 else 2, **({"change": "CHG-431"} if w >= 2 else {})})
    vulns = [{"name": "V-1987 libxml", "open_days": 3}]
    if w >= 2:
        vulns.append({"name": "V-2041 openssl", "open_days": 9 + 7 * (w - 2)})
    return {
        "iam_users": users, "iam_keys": keys, "s3": s3,
        "cloudtrail": [{"name": "org-trail", "validated": True}, {"name": "eu-trail", "validated": True}],
        "kms": [{"name": "data-key", "rotation": True}, {"name": "logs-key", "rotation": True}],
        "sg": sg, "repos": repos,
        "access_review": [{"name": "Production AWS quarterly review", "age_days": 70 + t}],
        "vulns": vulns,
        "rds": [{"name": "orders-db", "retention_days": 35}, {"name": "ledger-db", "retention_days": 35}],
        "dsr": [{"name": "DSR-77 deletion request", "open_days": 12 + t}] if w >= 1 else [{"name": "DSR-71 access request", "open_days": 6}],
        "offboarding": [{"name": "leaver 2026-11", "days_to_disable": 0}, {"name": "leaver 2026-12", "days_to_disable": 1}],
        "subprocessors": [{"name": "Subprocessor register", "age_days": 250 + t}],
    }


REQUESTS = [
    "Show evidence that customer data in S3 is encrypted at rest",
    "Provide the latest user access review for production AWS",
    "How do you log and protect administrative activity?",
    "Evidence for SOC 2 CC6.6 network restrictions",
    "How quickly are GDPR privacy requests answered?",
    "Is the company FedRAMP authorized?",
    "Provide your latest penetration test report",
]

LABELLED = [
    ("Show evidence that customer data in S3 is encrypted at rest", "evidence", ["C03"]),
    ("Are storage buckets blocked from public access?", "evidence", ["C04"]),
    ("Provide the latest user access review for production AWS", "evidence", ["C09"]),
    ("How do you log administrative activity in the cloud account?", "evidence", ["C05"]),
    ("Evidence for SOC 2 CC6.6 network restrictions", "evidence", ["C07"]),
    ("Is MFA enforced for everyone who can sign in to the console?", "evidence", ["C01"]),
    ("How quickly are GDPR privacy requests answered?", "evidence", ["C12"]),
    ("Show how code changes are reviewed before release", "evidence", ["C08"]),
    ("What is your database backup retention?", "evidence", ["C11"]),
    ("How do you track critical vulnerability remediation?", "evidence", ["C10"]),
    ("When did you last review your subprocessors?", "evidence", ["C14"]),
    ("How fast are leavers removed from systems?", "evidence", ["C13"]),
    ("Is KMS key rotation turned on?", "evidence", ["C06"]),
    ("Evidence for ISO 27001 A.8.24 cryptography", "evidence", ["C03", "C06"]),
    ("Is the company FedRAMP authorized?", "authorization", []),
    ("Can you confirm you are SOC 2 certified?", "authorization", []),
    ("Provide your latest penetration test report", "no-evidence", []),
    ("What is the company's holiday policy?", "no-evidence", []),
]
