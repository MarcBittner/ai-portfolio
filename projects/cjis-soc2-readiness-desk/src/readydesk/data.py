"""Invented company: staff, laptops, controls, dated evidence and auditor requests."""
from __future__ import annotations

from datetime import date, timedelta

TODAY = date(2026, 12, 15)
WINDOW_START = date(2026, 4, 1)
WINDOW_END = date(2027, 3, 31)


def _ago(days: int) -> str:
    return (TODAY - timedelta(days=days)).isoformat()


# id, name, role, CJI access, MFA, fingerprint check, days since awareness training, left (days ago), account active, access reviewed
_USERS = (
    ("u01", "Ada Penrose", "Cloud infrastructure", True, True, True, 40, None, True, True),
    ("u02", "Ben Okafor", "Developer", True, True, True, 120, None, True, True),
    ("u03", "Carla Mendes", "Developer", True, False, True, 75, None, True, False),
    ("u04", "Dev Raman", "Client success", True, True, False, 20, None, True, False),
    ("u05", "Elin Sato", "Client success", True, True, True, 402, None, True, True),
    ("u06", "Farid Haddad", "Product", False, True, False, 90, None, True, True),
    ("u07", "Grace Lind", "Sales", False, True, False, 33, None, True, True),
    ("u08", "Hugo Barros", "Developer", True, True, True, 61, 12, True, False),
    ("u09", "Iris Kwan", "Support", True, True, True, 15, None, True, True),
    ("u10", "Jonas Weber", "Engineering and QA", True, True, True, 200, None, True, True),
    ("u11", "Kemi Adeyemi", "Operations", False, True, False, 58, 30, False, True),
    ("u12", "Luca Ferrari", "Support", True, True, True, 98, None, True, False),
)

# id, owner, os, disk encrypted, endpoint protection, days since OS update, screen lock minutes
_DEVICES = (
    ("LT-101", "u01", "macOS", True, True, 6, 5),
    ("LT-102", "u02", "macOS", True, True, 11, 10),
    ("LT-103", "u03", "Windows", True, True, 52, 15),
    ("LT-104", "u04", "Windows", False, True, 9, 15),
    ("LT-105", "u05", "Windows", True, True, 14, 15),
    ("LT-106", "u06", "macOS", True, True, 3, 10),
    ("LT-107", "u07", "macOS", True, True, 21, 10),
    ("LT-108", "u08", "macOS", True, True, 18, 10),
    ("LT-109", "u09", "Windows", True, False, 4, 15),
    ("LT-110", "u10", "Windows", True, True, 8, 60),
    ("LT-112", "u12", "Windows", True, True, 12, 15),
)


def users() -> list[dict]:
    keys = ("id", "name", "role", "cji", "mfa", "fingerprint", "training_days", "left_days", "active", "reviewed")
    return [dict(zip(keys, row, strict=True)) for row in _USERS]


def devices() -> list[dict]:
    keys = ("id", "owner", "os", "encrypted", "edr", "patch_days", "lock_minutes")
    return [dict(zip(keys, row, strict=True)) for row in _DEVICES]


# id, title, SOC 2 criteria, CJIS Security Policy 5.9 area, NIST SP 800-53 control, live check, severity 1-5, effort in weeks, owner
_CONTROLS = (
    ("C01", "Multi-factor authentication for everyone who can reach CJI", "CC6.1", "5.6", "IA-2", "mfa", 5, 1, "Security"),
    ("C02", "Accounts removed when someone leaves", "CC6.2", "5.5", "AC-2", "leavers", 5, 1, "Operations"),
    ("C03", "Periodic user access review", "CC6.3", "5.5", "AC-6", "review", 4, 2, "Security"),
    ("C04", "Fingerprint background check before CJI access", "CC1.4", "5.12", "PS-3", "fingerprint", 5, 6, "Operations"),
    ("C05", "Security awareness training within the last year", "CC2.2", "5.2", "AT-2", "training", 3, 1, "Security"),
    ("C06", "Laptop disks encrypted", "CC6.7", "5.10", "SC-28", "encryption", 5, 1, "Security"),
    ("C07", "Endpoint protection running on every laptop", "CC6.8", "5.10", "SI-3", "edr", 4, 1, "Security"),
    ("C08", "Operating system updates within 30 days", "CC7.1", "5.10", "SI-2", "patch", 4, 2, "Security"),
    ("C09", "Screen locks after 30 minutes or less", "CC6.1", "5.5", "AC-11", "lock", 2, 1, "Security"),
    ("C10", "Audit logs for evidence records reviewed weekly", "CC7.2", "5.4", "AU-6", None, 4, 3, "Cloud infrastructure"),
    ("C11", "CJI encrypted in transit and at rest with validated modules", "CC6.7", "5.10", "SC-13", None, 5, 8, "Cloud infrastructure"),
    ("C12", "Incident response plan exercised by tabletop", "CC7.4", "5.3", "IR-3", None, 4, 3, "Security"),
    ("C13", "Annual penetration test with findings tracked to closure", "CC4.1", "5.10", "CA-8", None, 4, 4, "Security"),
    ("C14", "Vendor security reviewed before use and yearly", "CC9.2", "5.1", "SA-9", None, 3, 3, "Security"),
    ("C15", "Risk register reviewed each quarter", "CC3.2", "5.11", "RA-3", None, 3, 2, "Operations"),
    ("C16", "Backup restore and disaster recovery test", "A1.3", "none", "CP-4", None, 3, 3, "Cloud infrastructure"),
)


def controls() -> list[dict]:
    keys = ("id", "title", "soc2", "cjis", "nist", "check", "severity", "weeks", "owner")
    return [dict(zip(keys, row, strict=True)) for row in _CONTROLS]


# id, control, what it is, days old, cadence in days, can the platform collect it again, a fault it records
def evidence() -> list[dict]:
    rows = (
        ("E01", "C01", "Directory export: sign-in factors per user", 2, 30, True, ""),
        ("E02", "C02", "Offboarding tickets matched to the directory", 9, 30, True, ""),
        ("E03", "C03", "Signed user access review", 131, 90, False, ""),
        ("E04", "C04", "Fingerprint screening results by person", 27, 90, False, ""),
        ("E05", "C05", "Training completion report", 112, 90, True, ""),
        ("E06", "C06", "Device report: disk encryption", 2, 30, True, ""),
        ("E07", "C07", "Device report: endpoint agent health", 2, 30, True, ""),
        ("E08", "C08", "Device report: patch level", 2, 30, True, ""),
        ("E09", "C09", "Device policy export: screen lock", 2, 30, True, ""),
        ("E10", "C10", "Weekly audit log review notes", 44, 7, False, ""),
        ("E11", "C11", "Cloud encryption settings and module certificates", 20, 90, True,
         "One backup bucket uses a module with no FIPS 140 certificate on file."),
        ("E12", "C12", "Tabletop exercise report", 410, 365, False, ""),
        ("E13", "C13", "Penetration test report and findings tracker", 160, 365, False, ""),
        ("E14", "C14", "Vendor review files", 77, 365, False, ""),
        ("E15", "C15", "Risk register with review sign-off", 48, 90, False, ""),
        ("E16", "C16", "Restore test record", 95, 180, False, ""),
    )
    return [{"id": e, "control": c, "title": t, "collected": _ago(d), "cadence": k, "auto": a, "finding": f}
            for e, c, t, d, k, a, f in rows]


REQUESTS = (
    ("R1", "Auditor", "Show that everyone with access to criminal justice information signs in with MFA.", ("C01",)),
    ("R2", "Auditor", "How do you remove access when an employee leaves, and can you show it for this period?", ("C02", "C03")),
    ("R3", "Agency CJIS officer", "Have all staff who can see our case evidence passed a fingerprint background check?", ("C04",)),
    ("R4", "Customer questionnaire", "Are company laptops encrypted, patched and protected?", ("C06", "C07", "C08")),
    ("R5", "Agency CJIS officer", "When did you last exercise your incident response plan?", ("C12",)),
    ("R6", "Customer questionnaire", "Do you get an annual penetration test and track the findings?", ("C13",)),
)
