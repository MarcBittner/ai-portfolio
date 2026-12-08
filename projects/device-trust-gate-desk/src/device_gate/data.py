"""Fictional tenant: 16 users, 16 devices (Jamf and Intune), 6 apps in 3 tiers."""
from __future__ import annotations

import copy

AS_OF = "2026-12-08"
MIN_OS = {"macOS": (14, 6), "Windows": (10, 0, 22631)}

APPS = {
    "ledger-close": {"tier": 1, "sox": True},
    "payroll": {"tier": 1, "sox": True},
    "aws-prod-console": {"tier": 1, "sox": True},
    "crm": {"tier": 2, "sox": False},
    "source-code": {"tier": 2, "sox": False},
    "wiki": {"tier": 3, "sox": False},
}

USERS = {
    "dana.reyes": {"name": "Dana Reyes", "apps": ["ledger-close", "payroll", "wiki"]},
    "omar.haddad": {"name": "Omar Haddad", "apps": ["ledger-close", "wiki"]},
    "priya.nair": {"name": "Priya Nair", "apps": ["aws-prod-console", "source-code", "wiki"]},
    "tom.becker": {"name": "Tom Becker", "apps": ["aws-prod-console", "source-code", "wiki"]},
    "lena.fischer": {"name": "Lena Fischer", "apps": ["source-code", "wiki"]},
    "sam.ortiz": {"name": "Sam Ortiz", "apps": ["crm", "wiki"]},
    "mia.chen": {"name": "Mia Chen", "apps": ["crm", "wiki"]},
    "ravi.patel": {"name": "Ravi Patel", "apps": ["aws-prod-console", "source-code", "wiki"]},
    "hana.kim": {"name": "Hana Kim", "apps": ["payroll", "wiki"]},
    "jon.weiss": {"name": "Jon Weiss", "apps": ["crm", "wiki"]},
    "ana.costa": {"name": "Ana Costa", "apps": ["ledger-close", "wiki"]},
    "ben.okoye": {"name": "Ben Okoye", "apps": ["source-code", "wiki"]},
    "cara.lind": {"name": "Cara Lind", "apps": ["crm", "wiki"]},
    "eli.park": {"name": "Eli Park", "apps": ["source-code", "wiki"]},
    "zoe.hart": {"name": "Zoe Hart", "apps": ["source-code", "wiki"]},
    "max.roe": {"name": "Max Roe", "apps": ["wiki"]},
}


def _d(did, owner, platform, mdm, os_version, enc, edr, patch, checkin, managed=True):
    return {"id": did, "owner": owner, "platform": platform, "mdm": mdm, "os": os_version,
            "encrypted": enc, "edr": edr, "patch_age": patch, "checkin_days": checkin,
            "managed": managed}


DEVICES = [
    _d("d01", "dana.reyes", "macOS", "Jamf", "14.7.1", True, "healthy", 12, 1),
    _d("d02", "omar.haddad", "macOS", "Jamf", "14.4", True, "healthy", 40, 2),
    _d("d03", "priya.nair", "Windows", "Intune", "10.0.22631.4460", True, "healthy", 9, 0),
    _d("d04", "tom.becker", "macOS", "Jamf", "14.7", False, "healthy", 20, 3),
    _d("d05", "lena.fischer", "Windows", "Intune", "10.0.22631.4317", True, "missing", 25, 1),
    _d("d06", "sam.ortiz", "macOS", "Jamf", "15.1", True, "healthy", 8, 1),
    _d("d07", "mia.chen", "Windows", "Intune", "10.0.22621.4317", True, "stale", 70, 5),
    _d("d08", "ravi.patel", "macOS", "Jamf", "14.7", True, "healthy", 33, 2),
    _d("d09", "hana.kim", "Windows", "Intune", "10.0.22631.4460", True, "healthy", 5, 9),
    _d("d10", "jon.weiss", "macOS", "Jamf", "14.7.1", True, "healthy", 15, 1),
    _d("d11", "ana.costa", "macOS", "Jamf", "14.7.1", True, "healthy", 11, 1),
    _d("d12", "ben.okoye", "macOS", "Jamf", "14.7", True, "healthy", 50, 38),
    _d("d13", "cara.lind", "macOS", "Jamf", "14.7", True, "healthy", 7, 2),
    _d("d14", "eli.park", "Windows", "Intune", "10.0.22631.4317", True, "missing", 20, 1),
    _d("d15", "zoe.hart", "macOS", "Jamf", "14.7", False, "healthy", 14, 2),
    _d("d16", "max.roe", "Windows", "Intune", "10.0.22631.4460", False, "unknown", 0, 0, managed=False),
]

LEAVE = {"ben.okoye": {"until": "2027-01-05", "ref": "HR-4471"}}

EXCEPTIONS = [
    {"id": "EX-12", "device": "d14", "check": "edr", "expires": "2026-12-15",
     "reason": "contractor loaner during onboarding, sensor install scheduled", "approved_by": "security"},
    {"id": "EX-09", "device": "d15", "check": "encryption", "expires": "2026-11-20",
     "reason": "FileVault migration", "approved_by": "security"},
]

APPROVERS = {"priya.nair": "IT systems administrator", "it.manager": "IT manager"}


def tenant() -> dict:
    return {"devices": copy.deepcopy(DEVICES), "exceptions": copy.deepcopy(EXCEPTIONS),
            "leave": copy.deepcopy(LEAVE)}
