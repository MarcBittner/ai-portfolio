"""Synthetic company: the settings kept in Git for four IT platforms, the fleet they apply to, and certificates."""
from datetime import date

AS_OF = date(2026, 3, 2)
OWNERS = {"okta": "priya", "jamf": "marco", "intune": "lena", "gworkspace": "sam"}
PLATFORMS = {"okta": "Okta", "jamf": "Jamf (Mac)", "intune": "Intune (Windows)", "gworkspace": "Google Workspace"}

SETTINGS = {
    "okta.admin_factor": {"label": "Sign-in factor required for admins", "values": ["webauthn", "push", "sms"]},
    "okta.break_glass_excluded": {"label": "Emergency accounts excluded from sign-on policy", "values": [True, False]},
    "okta.session_hours": {"label": "Session lifetime in hours", "range": [1, 168]},
    "okta.chat_deprovisioning": {"label": "Chat app removes accounts when people leave (SCIM)", "values": [True, False]},
    "jamf.filevault_required": {"label": "Disk encryption required on Macs", "values": [True, False]},
    "jamf.min_macos": {"label": "Oldest macOS allowed to sign in", "range": [12, 16]},
    "intune.bitlocker_required": {"label": "Disk encryption required on Windows", "values": [True, False]},
    "intune.grace_days": {"label": "Days a non-compliant laptop keeps access", "range": [0, 30]},
    "gworkspace.external_sharing": {"label": "Who files can be shared with", "values": ["company_only", "allowlist", "anyone"]},
    "gworkspace.two_step_enforced": {"label": "Two-step verification enforced", "values": [True, False]},
}

GIT = {
    "okta.admin_factor": "push",
    "okta.break_glass_excluded": True,
    "okta.session_hours": 12,
    "okta.chat_deprovisioning": True,
    "jamf.filevault_required": True,
    "jamf.min_macos": 13,
    "intune.bitlocker_required": True,
    "intune.grace_days": 7,
    "gworkspace.external_sharing": "allowlist",
    "gworkspace.two_step_enforced": True,
}

# Changes someone made in an admin console without a pull request.
CONSOLE_EDITS = {
    "okta.session_hours": (72, "console edit by a helpdesk admin, 9 days ago"),
    "jamf.filevault_required": (False, "turned off while troubleshooting one laptop, 3 days ago"),
    "gworkspace.external_sharing": ("anyone", "changed to unblock a vendor upload, yesterday"),
    "intune.grace_days": (3, "tightened in the console during an audit, 20 days ago"),
}

ADMINS = [{"name": f"admin{i:02d}", "security_key": i not in (3, 7, 11)} for i in range(1, 13)]
MACS = [12] * 6 + [13] * 31 + [14] * 118 + [15] * 85
WINDOWS_NONCOMPLIANT, WINDOWS_TOTAL = 9, 74

CERTS = [
    {"id": "wifi-radius", "name": "Office Wi-Fi 802.1X server certificate", "days": 5, "lead": 14, "owner": "network",
     "breaks": "no laptop can join office Wi-Fi", "runbook": "issue from the internal CA, load on RADIUS, test one site, then the rest"},
    {"id": "apns", "name": "Apple Push certificate", "days": 19, "lead": 30, "owner": "marco",
     "breaks": "Macs and iPhones stop taking management commands; letting it lapse means re-enrolling every device",
     "runbook": "renew with the same Apple ID, upload to Jamf, send a test command"},
    {"id": "saml-payroll", "name": "SAML signing certificate for the payroll app", "days": 27, "lead": 21, "owner": "priya",
     "breaks": "nobody can sign in to payroll", "runbook": "add the second certificate in Okta, upload to the app, switch, remove the old one"},
    {"id": "tls-intranet", "name": "Intranet TLS certificate", "days": 74, "lead": 21, "owner": "",
     "breaks": "browsers refuse the intranet", "runbook": ""},
    {"id": "domain", "name": "Primary domain registration", "days": 211, "lead": 60, "owner": "sam",
     "breaks": "mail and sign-in stop", "runbook": "confirm auto-renew and the card on file"},
]
