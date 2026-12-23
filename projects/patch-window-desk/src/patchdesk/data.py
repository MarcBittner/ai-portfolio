"""Invented sample environment."""
from datetime import date, timedelta

TODAY = date(2027, 3, 1)


def day(n: int) -> str:
    return (TODAY + timedelta(days=n)).isoformat()


SERVERS = [
    {"id": "web-01", "os": "Linux", "role": "Public data website", "account": "public-web", "group": "web",
     "pending": ["kernel", "openssl", "nginx"]},
    {"id": "web-02", "os": "Linux", "role": "Public data website", "account": "public-web", "group": "web",
     "pending": ["kernel", "openssl", "nginx"]},
    {"id": "files-01", "os": "Windows", "role": "Analyst file share", "account": "analytics", "group": "files",
     "pending": ["2027-02 cumulative update"]},
    {"id": "pkg-01", "os": "Linux", "role": "Internal package repository", "account": "analytics", "group": "pkg",
     "pending": ["kernel", "python3"]},
    {"id": "ad-01", "os": "Windows", "role": "Directory and single sign-on", "account": "identity", "group": "ad",
     "pending": ["2027-02 cumulative update", ".NET runtime"]},
]

RELEASES = [
    {"date": day(3), "name": "Website data refresh"},
    {"date": day(10), "name": "Website query tool release"},
]

# (server, title, severity, fixed_by): fixed_by "patch" clears on the rescan after patching.
FINDINGS = [
    ("web-01", "OpenSSL below vendor fixed version", "critical", "patch"),
    ("web-02", "OpenSSL below vendor fixed version", "critical", "patch"),
    ("web-01", "TLS 1.0 still enabled on listener", "high", "config"),
    ("pkg-01", "Linux kernel privilege escalation", "high", "patch"),
    ("files-01", "SMB signing not required", "medium", "config"),
    ("ad-01", "Missing Windows cumulative update", "high", "patch"),
    ("pkg-01", "Audit log rules incomplete (STIG)", "medium", "config"),
    ("files-01", "Missing Windows cumulative update", "high", "patch"),
]
FOUND_DAYS_AGO = [20, 20, 45, 12, 100, 40, 30, 8]
CONTROLS = {"patch": "SI-2 Flaw remediation", "config": "CM-6 Configuration settings"}

RINGS = [
    {"name": "Pilot", "users": 12},
    {"name": "Wave 1", "users": 60},
    {"name": "Everyone", "users": 108},
]
IMAGE = {"name": "analyst-desktop 2027.03", "changes": "Python 3.12, R 4.4, VS Code 1.97"}
CHECKS = ["Python starts and imports pandas", "R installs a package from the internal repository",
          "VS Code opens with the approved extensions", "Home and team drives map"]

COSTS = [
    {"service": "WorkSpaces", "spend": 6120, "budget": 6500},
    {"service": "EC2 and RDS", "spend": 4380, "budget": 4600},
    {"service": "S3 and Storage Gateway", "spend": 910, "budget": 1100},
    {"service": "Amazon Bedrock", "spend": 640, "budget": 500},
]
