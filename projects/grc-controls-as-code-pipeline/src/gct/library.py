"""Control tests, the requirement catalog they map to, and synthetic infrastructure snapshots.

The mapping is a short paraphrase made for the demo. It is not an official crosswalk.
"""

REFS: dict[str, dict[str, str]] = {
    "SOC 2": {"CC1.4": "Competence and training", "CC6.1": "Logical access and encryption", "CC6.2": "Credential lifecycle",
              "CC6.6": "Network boundary protection", "CC6.7": "Data in transit", "CC7.1": "Vulnerability detection",
              "CC7.2": "Monitoring and logging", "CC8.1": "Controlled change management", "A1.2": "Backup and recovery"},
    "ISO 27001": {"A.6.3": "Security awareness training", "A.5.18": "Access rights", "A.8.5": "Secure authentication",
                  "A.8.9": "Configuration management", "A.8.13": "Information backup", "A.8.15": "Logging",
                  "A.8.20": "Network security", "A.8.24": "Use of cryptography", "A.8.28": "Secure coding"},
    "PCI DSS": {"1.4": "Network access controls", "3.5": "Stored data protected", "4.2": "Data in transit protected",
                "6.3": "Vulnerabilities identified and fixed", "8.4": "MFA", "10.2": "Audit logs recorded",
                "10.5": "Audit log retention", "12.6": "Security awareness"},
    "HIPAA": {"164.308(a)(5)": "Security awareness and training", "164.308(a)(7)": "Contingency plan",
              "164.312(a)(2)(iv)": "Encryption at rest", "164.312(b)": "Audit controls", "164.312(d)": "Person authentication",
              "164.312(e)(1)": "Transmission security"},
    "NIST 800-53": {"AC-3": "Access enforcement", "AC-6": "Least privilege", "AT-2": "Awareness training",
                    "AU-2": "Event logging", "AU-11": "Audit record retention", "CA-2": "Control assessments",
                    "CM-6": "Configuration settings", "CM-7": "Least functionality", "CM-8": "Component inventory",
                    "CP-9": "System backup", "IA-2": "Identification and authentication", "IA-5": "Authenticator management",
                    "RA-5": "Vulnerability monitoring", "SA-11": "Developer testing", "SC-7": "Boundary protection",
                    "SC-8": "Transmission confidentiality", "SC-13": "Cryptographic protection",
                    "SC-28": "Protection at rest", "SI-2": "Flaw remediation", "SI-7": "Software integrity"},
}
FEDRAMP_MODERATE = set(REFS["NIST 800-53"])
FAMILIES = {"AC": "Access control", "AT": "Awareness and training", "AU": "Audit and accountability",
            "CA": "Assessment", "CM": "Configuration management", "CP": "Contingency planning",
            "IA": "Identification and authentication", "RA": "Risk assessment", "SA": "System acquisition",
            "SC": "System and communications protection", "SI": "System integrity"}


def _t(tid, title, rtype, field, op, value, sev, owner, maps, kw, profile=None):
    return {"id": tid, "title": title, "type": rtype, "field": field, "op": op, "value": value, "sev": sev,
            "owner": owner, "maps": maps, "keywords": kw, "profile": profile}


TESTS: list[dict] = [
    _t("T01", "Object storage encrypted with a managed key", "s3_bucket", "encryption", "eq", "aws:kms", "high", "Platform",
       {"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.24"], "PCI DSS": ["3.5"], "HIPAA": ["164.312(a)(2)(iv)"], "NIST 800-53": ["SC-28"]},
       ["encrypt", "rest", "storage", "bucket"]),
    _t("T02", "Object storage blocks public access", "s3_bucket", "public_access_blocked", "true", None, "high", "Platform",
       {"SOC 2": ["CC6.6"], "ISO 27001": ["A.8.20"], "PCI DSS": ["1.4"], "NIST 800-53": ["AC-3"]},
       ["public", "bucket", "storage", "exposed"]),
    _t("T03", "Every human account uses MFA", "iam_user", "mfa_enabled", "true", None, "high", "IT Security",
       {"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.5"], "PCI DSS": ["8.4"], "HIPAA": ["164.312(d)"], "NIST 800-53": ["IA-2"]},
       ["mfa", "multi-factor", "authentication", "administrator", "admin", "2fa"]),
    _t("T04", "Access keys rotated within 90 days", "iam_user", "access_key_age_days", "lte", 90, "med", "IT Security",
       {"SOC 2": ["CC6.2"], "ISO 27001": ["A.5.18"], "NIST 800-53": ["IA-5"]},
       ["key", "rotation", "rotate", "credential", "secret"]),
    _t("T05", "SSH is not open to the internet", "security_group", "ssh_open_world", "false", None, "high", "Platform",
       {"SOC 2": ["CC6.6"], "ISO 27001": ["A.8.20"], "PCI DSS": ["1.4"], "NIST 800-53": ["SC-7"]},
       ["network", "firewall", "ssh", "segmentation", "perimeter"]),
    _t("T06", "Database backups kept at least 7 days", "database", "backup_retention_days", "gte", 7, "med", "Data",
       {"SOC 2": ["A1.2"], "ISO 27001": ["A.8.13"], "HIPAA": ["164.308(a)(7)"], "NIST 800-53": ["CP-9"]},
       ["backup", "recovery", "disaster", "retention", "continuity"]),
    _t("T07", "Database encrypted at rest", "database", "encrypted", "true", None, "high", "Data",
       {"SOC 2": ["CC6.1"], "ISO 27001": ["A.8.24"], "PCI DSS": ["3.5"], "HIPAA": ["164.312(a)(2)(iv)"], "NIST 800-53": ["SC-28"]},
       ["encrypt", "rest", "database", "customer data", "data"]),
    _t("T08", "Audit trail enabled in every region", "audit_log", "multi_region", "true", None, "med", "Security Ops",
       {"SOC 2": ["CC7.2"], "ISO 27001": ["A.8.15"], "PCI DSS": ["10.2"], "HIPAA": ["164.312(b)"], "NIST 800-53": ["AU-2"]},
       ["audit", "logging", "log", "monitor", "trail"]),
    _t("T09", "Audit logs retained at least 365 days", "audit_log", "retention_days", "gte", 365, "med", "Security Ops",
       {"SOC 2": ["CC7.2"], "PCI DSS": ["10.5"], "NIST 800-53": ["AU-11"]},
       ["log", "retention", "audit", "retain"]),
    _t("T10", "No privileged containers", "k8s_workload", "privileged", "false", None, "high", "Platform",
       {"ISO 27001": ["A.8.9"], "NIST 800-53": ["CM-7", "AC-6"]}, ["container", "kubernetes", "privilege", "least privilege"]),
    _t("T11", "Containers run as non-root", "k8s_workload", "run_as_non_root", "true", None, "med", "Platform",
       {"ISO 27001": ["A.8.9"], "NIST 800-53": ["CM-6", "AC-6"]}, ["container", "kubernetes", "root", "hardening"]),
    _t("T12", "Static analysis runs on every build", "pipeline", "sast_enabled", "true", None, "med", "Engineering",
       {"SOC 2": ["CC8.1"], "ISO 27001": ["A.8.28"], "PCI DSS": ["6.3"], "NIST 800-53": ["SA-11"]},
       ["sast", "static", "code", "secure development", "sdlc", "scan"]),
    _t("T13", "Build produces an SBOM", "pipeline", "sbom_generated", "true", None, "med", "Engineering",
       {"SOC 2": ["CC8.1"], "NIST 800-53": ["CM-8"]}, ["sbom", "supply chain", "dependency", "component", "inventory"]),
    _t("T14", "Build artifacts are signed", "pipeline", "artifact_signed", "true", None, "med", "Engineering",
       {"SOC 2": ["CC8.1"], "NIST 800-53": ["SI-7"]}, ["signed", "signing", "slsa", "integrity", "supply chain", "provenance"]),
    _t("T15", "No open critical vulnerabilities at release", "pipeline", "critical_vulns_open", "lte", 0, "high", "Engineering",
       {"SOC 2": ["CC7.1"], "PCI DSS": ["6.3"], "NIST 800-53": ["RA-5", "SI-2"]},
       ["vulnerab", "patch", "critical", "cve", "remediat"]),
    _t("T16", "TLS 1.2 or newer on public endpoints", "endpoint", "tls_min_version", "gte", 1.2, "high", "Platform",
       {"SOC 2": ["CC6.7"], "ISO 27001": ["A.8.24"], "PCI DSS": ["4.2"], "HIPAA": ["164.312(e)(1)"], "NIST 800-53": ["SC-8"]},
       ["tls", "transit", "encrypt", "https", "transmission"]),
    _t("T17", "Endpoints use FIPS-validated cryptography", "endpoint", "fips_validated", "true", None, "high", "Platform",
       {"NIST 800-53": ["SC-13"]}, ["fips", "fedramp", "federal", "cryptograph"], profile="fedramp"),
]
BY_ID = {t["id"]: t for t in TESTS}
DUE = {"high": 30, "med": 60, "low": 90}


def _r(rtype, rid, **f):
    return {"type": rtype, "id": rid, **f}


def _good_set(pfx: str, fips: bool = False) -> list[dict]:
    return [
        _r("s3_bucket", f"{pfx}-data", encryption="aws:kms", public_access_blocked=True),
        _r("iam_user", f"{pfx}-admin", mfa_enabled=True, access_key_age_days=40),
        _r("security_group", f"{pfx}-bastion", ssh_open_world=False),
        _r("database", f"{pfx}-db", encrypted=True, backup_retention_days=14),
        _r("audit_log", f"{pfx}-trail", multi_region=True, retention_days=400),
        _r("k8s_workload", f"{pfx}-api", privileged=False, run_as_non_root=True),
        _r("pipeline", f"{pfx}-ci", sast_enabled=True, sbom_generated=True, artifact_signed=True, critical_vulns_open=0),
        _r("endpoint", f"{pfx}-public", tls_min_version=1.3, fips_validated=fips),
    ]


SCENARIOS: list[dict] = [
    {"id": "release", "title": "Payments API release 4.18", "profile": "commercial",
     "blurb": "A normal release with a handful of real-world drifts: an unencrypted export bucket, an admin without MFA, SSH open to the world.",
     "resources": [
         _r("s3_bucket", "invoices-archive", encryption="aws:kms", public_access_blocked=True),
         _r("s3_bucket", "export-staging", encryption="none", public_access_blocked=False),
         _r("iam_user", "alice-admin", mfa_enabled=False, access_key_age_days=140),
         _r("iam_user", "bob-dev", mfa_enabled=True, access_key_age_days=30),
         _r("security_group", "sg-bastion", ssh_open_world=True),
         _r("database", "orders-db", encrypted=True, backup_retention_days=3),
         _r("audit_log", "org-trail", multi_region=True, retention_days=400),
         _r("k8s_workload", "payments-api", privileged=False, run_as_non_root=True),
         _r("k8s_workload", "batch-worker", privileged=True, run_as_non_root=False),
         _r("pipeline", "payments-api-ci", sast_enabled=True, sbom_generated=True, artifact_signed=False, critical_vulns_open=2),
         _r("endpoint", "api-public", tls_min_version=1.2, fips_validated=False)]},
    {"id": "clean", "title": "Internal tools release (clean)", "profile": "commercial",
     "blurb": "Every automated test passes. The gate lets the release through; only the manual requirements remain.",
     "resources": _good_set("tools")},
    {"id": "federal", "title": "Federal enclave candidate", "profile": "fedramp",
     "blurb": "Same engine with the federal profile on: FIPS-validated cryptography is now required, and the gaps look different.",
     "resources": [
         _r("s3_bucket", "enclave-data", encryption="aws:kms", public_access_blocked=True),
         _r("iam_user", "ops-admin", mfa_enabled=True, access_key_age_days=60),
         _r("security_group", "sg-enclave", ssh_open_world=False),
         _r("database", "enclave-db", encrypted=True, backup_retention_days=14),
         _r("audit_log", "enclave-trail", multi_region=True, retention_days=90),
         _r("k8s_workload", "enclave-api", privileged=False, run_as_non_root=True),
         _r("pipeline", "enclave-ci", sast_enabled=True, sbom_generated=False, artifact_signed=True, critical_vulns_open=0),
         _r("endpoint", "enclave-gw", tls_min_version=1.2, fips_validated=False)]},
]
QUESTIONS = [
    "Do you encrypt customer data at rest?",
    "Do you enforce multi-factor authentication for administrators?",
    "Do you maintain an SBOM and sign build artifacts?",
    "Are you FedRAMP authorized?",
]
