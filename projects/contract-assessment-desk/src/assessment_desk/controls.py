"""Control tests over a cloud configuration snapshot. Each returns the settings it read, as evidence."""

from collections.abc import Callable
from dataclasses import dataclass

# HIPAA cites are 45 CFR 164 subparts; SOC 2 are Trust Services Criteria; ISO are 27001:2022 Annex A.


@dataclass(frozen=True)
class Control:
    id: str
    title: str
    severity: str
    frameworks: dict[str, str]
    kind: str
    ok: Callable[[dict], bool]
    fix: dict
    remediation: str


CONTROLS = [
    Control("CT-01", "Storage holding patient data is not public", "critical",
            {"HIPAA": "164.312(a)(1)", "SOC 2": "CC6.1", "ISO 27001": "A.8.3"},
            "storage", lambda r: not r["public_access"], {"public_access": False},
            "Turn on the public access block for the bucket or container."),
    Control("CT-02", "Data at rest is encrypted", "high",
            {"HIPAA": "164.312(a)(2)(iv)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
            "storage", lambda r: r["encrypted"], {"encrypted": True},
            "Enable default encryption with a managed key and re-copy existing objects."),
    Control("CT-03", "Database connections require TLS", "high",
            {"HIPAA": "164.312(e)(1)", "SOC 2": "CC6.7", "ISO 27001": "A.8.24"},
            "database", lambda r: r["require_tls"], {"require_tls": True},
            "Set the server parameter that refuses unencrypted connections."),
    Control("CT-04", "Database backups kept at least 30 days", "medium",
            {"HIPAA": "164.308(a)(7)(ii)(A)", "SOC 2": "A1.2", "ISO 27001": "A.8.13"},
            "database", lambda r: r["backup_days"] >= 30, {"backup_days": 35},
            "Raise the retention period and test one restore."),
    Control("CT-05", "No administration port open to the internet", "critical",
            {"HIPAA": "164.312(a)(1)", "SOC 2": "CC6.6", "ISO 27001": "A.8.20"},
            "firewall", lambda r: not (r["source"] == "0.0.0.0/0" and r["port"] in (22, 3389)), {"source": "10.20.0.0/16"},
            "Limit the rule to the VPN range or use a session broker."),
    Control("CT-06", "Every human account has multi-factor authentication", "high",
            {"HIPAA": "164.312(d)", "SOC 2": "CC6.1", "ISO 27001": "A.5.17"},
            "user", lambda r: r["mfa"], {"mfa": True},
            "Require enrolment at next sign-in; disable the account if unused."),
    Control("CT-07", "Audit logging on and kept at least 365 days", "medium",
            {"HIPAA": "164.312(b)", "SOC 2": "CC7.2", "ISO 27001": "A.8.15"},
            "audit_log", lambda r: r["enabled"] and r["retention_days"] >= 365, {"enabled": True, "retention_days": 400},
            "Enable the audit trail and set retention on the log store."),
]

BY_ID = {c.id: c for c in CONTROLS}


def run_controls(resources: list[dict]) -> list[dict]:
    results = []
    for c in CONTROLS:
        tested = [r for r in resources if r["kind"] == c.kind]
        failed = [r for r in tested if not c.ok(r)]
        status = "not tested" if not tested else "fail" if failed else "pass"
        results.append({"id": c.id, "title": c.title, "frameworks": c.frameworks, "status": status,
                        "tested": [dict(r) for r in tested], "failed": [r["name"] for r in failed]})
    return results
