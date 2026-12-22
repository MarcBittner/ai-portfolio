"""Invented customers. Vulnerability ids are deliberately not real CVE numbers."""


def _v(vuln_id, package, installed, fixed, severity, title):
    return {"vuln_id": vuln_id, "package": package, "installed": installed, "fixed": fixed, "severity": severity, "title": title}


def customers() -> list[dict]:
    fix_days = {"critical": 7, "high": 30, "medium": 90, "low": 180}
    return [
        {
            "id": "northfield", "name": "Northfield Health Network", "platform": "AWS", "frameworks": ["HIPAA", "SOC 2"],
            "every_days": 30, "fix_days": fix_days, "last_assessed_days_ago": 41,
            "image": "northfield/fhir-gateway:4.2",
            "resources": [
                {"kind": "storage", "name": "s3://nf-patient-exports", "public_access": True, "encrypted": True},
                {"kind": "storage", "name": "s3://nf-app-logs", "public_access": False, "encrypted": False},
                {"kind": "database", "name": "rds/fhir-primary", "require_tls": True, "backup_days": 7},
                {"kind": "firewall", "name": "sg-bastion", "source": "0.0.0.0/0", "port": 22},
                {"kind": "firewall", "name": "sg-web", "source": "0.0.0.0/0", "port": 443},
                {"kind": "user", "name": "j.okafor", "mfa": True},
                {"kind": "user", "name": "t.brandt-admin", "mfa": False},
                {"kind": "audit_log", "name": "cloudtrail", "enabled": True, "retention_days": 400},
            ],
            "vulns": [
                _v("DEMO-2026-1001", "openssl", "3.0.11", "3.0.15", "critical", "Remote code execution in TLS handshake"),
                _v("DEMO-2026-1002", "jackson-databind", "2.14.0", "2.17.1", "high", "Deserialisation of untrusted data"),
                _v("DEMO-2026-1003", "zlib1g", "1.2.13", "", "medium", "Heap overflow on crafted archive"),
            ],
            "history": {"DEMO-2026-1002": 41, "CT-04:rds/fhir-primary": 41},
        },
        {
            "id": "lakeside", "name": "Lakeside Clinic Group", "platform": "Azure", "frameworks": ["HIPAA", "ISO 27001"],
            "every_days": 90, "fix_days": fix_days, "last_assessed_days_ago": 84,
            "image": "lakeside/intake-api:2.9",
            "resources": [
                {"kind": "storage", "name": "blob/lk-referrals", "public_access": False, "encrypted": True},
                {"kind": "database", "name": "postgres/intake", "require_tls": False, "backup_days": 35},
                {"kind": "firewall", "name": "nsg-jump", "source": "10.20.0.0/16", "port": 3389},
                {"kind": "user", "name": "m.reyes", "mfa": True},
                {"kind": "audit_log", "name": "activity-log", "enabled": True, "retention_days": 90},
            ],
            "vulns": [_v("DEMO-2026-2001", "libxml2", "2.9.14", "2.12.7", "high", "Use after free when parsing XML")],
            "history": {"DEMO-2026-2001": 84},
        },
        {
            "id": "harbor", "name": "Harbor Regional Exchange", "platform": "GCP", "frameworks": ["SOC 2", "ISO 27001"],
            "every_days": 30, "fix_days": fix_days, "last_assessed_days_ago": 9,
            "image": "harbor/exchange-worker:1.6",
            "resources": [
                {"kind": "storage", "name": "gs://hx-message-archive", "public_access": False, "encrypted": True},
                {"kind": "database", "name": "cloudsql/routing", "require_tls": True, "backup_days": 30},
                {"kind": "firewall", "name": "fw-allow-https", "source": "0.0.0.0/0", "port": 443},
                {"kind": "user", "name": "a.singh", "mfa": True},
                {"kind": "audit_log", "name": "cloud-audit-logs", "enabled": True, "retention_days": 400},
            ],
            "vulns": [_v("DEMO-2026-3001", "curl", "7.88.1", "8.9.1", "medium", "Cookie leak across redirects")],
            "history": {"DEMO-2026-3001": 9},
        },
    ]
