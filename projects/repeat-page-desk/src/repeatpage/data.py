"""Thirty days of invented monitoring events. Day 1 is the oldest."""


def _events(rows):
    return [{"day": d, "time": t, "host": h, "fact": f} for d, t, h, f in rows]


PAGES = [
    {
        "id": "disk",
        "title": "Ubuntu server disk over 90% full",
        "where": "Ubuntu on Dell hardware and AWS",
        "checks": ["df -h, then du -xsh /var/* to see what grew", "journalctl --disk-usage",
                   "If the database directory grew, do not delete anything: add space or archive"],
        "fix_name": "Rotate and cap logs with Puppet",
        "fix_file": "log_cleanup.pp",
        "fix_when": "logs",
        "facts": {"logs": "Logs are the largest directory", "database": "Database files are the largest directory"},
        "refusal": "The database grew, not the logs. Deleting files would lose data.",
        "events": _events([
            (2, "02:10", "files-01", "logs"), (2, "02:40", "files-01", "logs"), (5, "03:05", "jump-01", "logs"),
            (8, "02:15", "files-01", "logs"), (11, "04:00", "reports-db", "database"),
            (11, "05:30", "reports-db", "database"), (14, "02:20", "files-01", "logs"), (19, "03:10", "jump-01", "logs"),
            (20, "02:05", "files-01", "logs"), (26, "02:30", "files-01", "logs"), (29, "01:50", "reports-db", "database"),
        ]),
    },
    {
        "id": "checkin",
        "title": "Mac stopped checking in to Jamf",
        "where": "Mac fleet (Jamf)",
        "checks": ["Last check-in and last MDM response in Jamf", "Does the Mac answer a blank push?",
                   "No answer at all for days: treat as lost or off and contact the owner"],
        "fix_name": "Redeploy the Jamf agent over MDM",
        "fix_file": "jamf_redeploy.py",
        "fix_when": "push-ok",
        "facts": {"push-ok": "Answers MDM push", "silent": "No answer to MDM push"},
        "refusal": "The Mac does not answer at all. It may be lost, so a person has to find it.",
        "events": _events([
            (1, "09:00", "MBP-SUPPORT-07", "push-ok"), (4, "09:00", "MBP-SALES-12", "push-ok"),
            (6, "09:00", "MBP-SUPPORT-07", "push-ok"), (9, "09:00", "MBP-DEV-03", "push-ok"),
            (12, "09:00", "MBP-SALES-02", "silent"), (13, "09:00", "MBP-SALES-02", "silent"),
            (16, "09:00", "MBP-SUPPORT-07", "push-ok"), (21, "09:00", "MBP-DEV-09", "push-ok"),
            (27, "09:00", "MBP-SALES-12", "push-ok"),
        ]),
    },
    {
        "id": "vpn",
        "title": "Site VPN tunnel down",
        "where": "Fortigate firewalls",
        "checks": ["Is the internet link at that site up?", "diagnose vpn tunnel list: is phase 2 still there?",
                   "Link down: call the internet provider, restarting the tunnel will not help"],
        "fix_name": "Dead peer detection and auto-negotiate",
        "fix_file": "fortigate_dpd.conf",
        "fix_when": "link-up",
        "facts": {"link-up": "Internet link is up", "link-down": "Internet link is down"},
        "refusal": "The internet link itself is down. Someone has to call the provider.",
        "events": _events([
            (3, "06:12", "fw-warehouse", "link-up"), (3, "06:55", "fw-warehouse", "link-up"),
            (7, "14:02", "fw-warehouse", "link-up"), (15, "11:30", "fw-datacenter", "link-down"),
            (15, "12:10", "fw-datacenter", "link-down"), (17, "06:08", "fw-warehouse", "link-up"),
            (24, "06:15", "fw-warehouse", "link-up"),
        ]),
    },
    {
        "id": "door",
        "title": "Door controller offline",
        "where": "Physical access, powered by a Meraki switch",
        "checks": ["Meraki switch port: link, power draw, last traffic", "Are other devices on the switch offline too?",
                   "Several offline at once: the switch or its power is the fault"],
        "fix_name": "Power-cycle that one Meraki port",
        "fix_file": "meraki_port_cycle.py",
        "fix_when": "one",
        "facts": {"one": "Only this controller is offline", "many": "Other devices on the switch are offline too"},
        "refusal": "Several devices dropped together. Cycling one port would hide a switch fault.",
        "events": _events([
            (4, "22:40", "door-lobby", "one"), (10, "23:05", "door-server-room", "one"), (13, "22:50", "door-lobby", "one"),
            (18, "07:45", "door-loading", "many"), (22, "22:55", "door-lobby", "one"), (28, "23:10", "door-lobby", "one"),
        ]),
    },
    {
        "id": "sophos",
        "title": "Sophos agent stopped on a Mac",
        "where": "Sophos, pushed through Jamf",
        "checks": ["Sophos Central: is tamper protection on?", "Jamf policy log for that Mac",
                   "Tamper protection off: find out who turned it off before restarting"],
        "fix_name": "Jamf policy restarts the agent",
        "fix_file": "sophos_restart.sh",
        "fix_when": "tamper-on",
        "facts": {"tamper-on": "Tamper protection is on", "tamper-off": "Tamper protection is off"},
        "refusal": "Tamper protection was off, so this may be deliberate. A person has to look.",
        "events": _events([
            (5, "10:20", "MBP-DEV-03", "tamper-on"), (9, "16:45", "MBP-FIN-01", "tamper-on"),
            (17, "08:30", "MBP-DEV-03", "tamper-on"), (23, "13:15", "MBP-DEV-11", "tamper-off"),
            (25, "09:40", "MBP-DEV-03", "tamper-on"),
        ]),
    },
]

SETTINGS = [
    {
        "id": "okta-admin-mfa", "system": "Okta", "setting": "Admin console sign-in",
        "wanted": "Phishing-resistant MFA for every admin", "live": "Any second factor",
        "who": "j.ortiz, by hand, 12 days ago",
        "locks_out": "break-glass@example.test has no security key and would be locked out of Okta.",
        "change": '''resource "okta_app_signon_policy_rule" "admins" {
  policy_id      = var.admin_console_policy_id
  name           = "admins-phishing-resistant"
  factor_mode    = "2FA"
  groups_included = [var.it_admins_group_id]
  users_excluded  = [var.break_glass_user_id]
  constraints = [jsonencode({ possession = { phishingResistant = "REQUIRED" } })]
}''',
    },
    {
        "id": "gws-sharing", "system": "Google Workspace", "setting": "Drive sharing outside the company",
        "wanted": "Off for Finance", "live": "Anyone with the link", "who": "m.chen, by hand, 3 days ago",
        "change": '''# Admin console policy for OU /Finance
drive_and_docs.external_sharing:
  externalSharingMode: DISALLOWED''',
    },
    {
        "id": "duo-bypass", "system": "Duo", "setting": "VPN user k.patel",
        "wanted": "Status: active (prompts for MFA)", "live": "Status: bypass (no prompt)",
        "who": "help desk, during a lost-phone ticket, 19 days ago",
        "change": '''# Duo Admin API
admin_api.update_user(user_id=USER_ID, status="active")''',
    },
    {
        "id": "jamf-filevault", "system": "Jamf", "setting": "FileVault disk encryption profile",
        "wanted": "All company Macs", "live": "3 Macs excluded by hand", "who": "j.ortiz, by hand, 41 days ago",
        "change": '''resource "jamfpro_macos_configuration_profile_plist" "filevault" {
  name     = "FileVault enforced"
  payloads = file("${path.module}/filevault.mobileconfig")
  scope {
    all_computers = true
  }
}''',
    },
    {
        "id": "sophos-tamper", "system": "Sophos", "setting": "Tamper protection on files-01",
        "wanted": "On", "live": "Off", "who": "r.diaz, while troubleshooting, 6 days ago",
        "change": '''# Sophos Endpoint API
POST /endpoint/v1/endpoints/{endpoint_id}/tamper-protection
{"enabled": true}''',
    },
]
