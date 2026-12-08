"""Synthetic tenant: services, KB articles, assets, directory and ticket history."""
from __future__ import annotations

SERVICES = {
    "vpn": {"name": "Corporate VPN", "queue": "Network & Access", "kw": ["vpn", "globalprotect", "tunnel"]},
    "sso": {"name": "SSO and MFA", "queue": "Identity", "kw": ["okta", "sso", "mfa", "2fa", "password", "locked out", "authenticator"]},
    "endpoint": {"name": "Laptops and endpoints", "queue": "Endpoint", "kw": ["laptop", "macbook", "monitor", "keyboard", "hardware"]},
    "atlassian": {"name": "Jira and Confluence", "queue": "Atlassian Platform", "kw": ["jira", "confluence", "jsm", "workflow", "automation rule", "portal"]},
    "slack": {"name": "Slack", "queue": "Collaboration", "kw": ["slack", "webhook", "channel"]},
    "printing": {"name": "Printing", "queue": "Workplace", "kw": ["printer", "print"]},
    "email": {"name": "Email and calendar", "queue": "Collaboration", "kw": ["email", "outlook", "calendar", "mailbox"]},
}
SECURITY_KW = ["phish", "malware", "ransomware", "leaked", "compromised", "suspicious login", "clicked a link", "stolen"]
SECURITY_QUEUE = "Security Operations"

TYPE_KW = {
    "incident": ["down", "outage", "cannot", "can't", "cant", "not working", "error", "failed", "failing", "broken", "slow", "won't", "jammed", "locked out", "stopped", "not syncing", "not loading"],
    "service_request": ["need", "request", "new hire", "starting", "onboard", "install", "license", "access to", "how do i", "reset", "set up"],
    "change": ["deploy", "upgrade", "change window", "migrate", "rollout", "roll out", "add an approval", "firewall rule", "modify the workflow", "schedule a change"],
    "problem": ["keeps happening", "recurring", "every day", "root cause", "again and again"],
}

KB = [
    {"id": "KB-101", "title": "Reset or re-enrol MFA after a lost phone", "service": "sso",
     "body": "Open the self-service portal, choose Reset MFA, verify with your manager approval code, then scan the new QR code in the authenticator app. Takes 5 minutes. If your phone was stolen also report it to Security."},
    {"id": "KB-102", "title": "VPN will not connect: first checks", "service": "vpn",
     "body": "Check the status page for a VPN incident. Quit and reopen the VPN client, switch Wi-Fi networks, and update the client to the latest version. If the client shows gateway unreachable for several people, an incident is already open."},
    {"id": "KB-103", "title": "Request a new laptop or accessory", "service": "endpoint",
     "body": "Submit a Hardware request in the portal with the start date and role. Standard laptops ship in 3 business days from stock. Managers approve; Endpoint ships and enrols the device."},
    {"id": "KB-104", "title": "Fix a jammed or offline printer", "service": "printing",
     "body": "Open the printer door and clear the paper path, then power-cycle the printer. If the display still shows an error, note the printer label and report it."},
    {"id": "KB-105", "title": "Unlock your account", "service": "sso",
     "body": "Accounts lock after 5 failed sign-ins. Wait 15 minutes or use Unlock Account in the self-service portal with your authenticator code."},
    {"id": "KB-106", "title": "Slack notifications from Jira stopped", "service": "slack",
     "body": "Check the channel mapping in the Jira Slack integration, confirm the webhook secret has not been rotated, and resend a test event from the automation rule audit log."},
    {"id": "KB-107", "title": "Raise a change request", "service": "atlassian",
     "body": "Changes to production tooling need a change request with a rollback plan and a CAB approval. Standard low-risk changes are pre-approved."},
    {"id": "KB-108", "title": "Calendar invites not syncing", "service": "email",
     "body": "Remove and re-add the account in your calendar app, then wait 10 minutes for the sync. Shared calendars refresh hourly."},
]

PRIORITY_MATRIX = {(3, 3): "P1", (3, 2): "P2", (2, 3): "P2", (3, 1): "P3", (2, 2): "P3", (1, 3): "P3", (2, 1): "P4", (1, 2): "P4", (1, 1): "P4"}
SLA = {"P1": (15, 240), "P2": (60, 480), "P3": (240, 1440), "P4": (480, 4320)}

DIRECTORY = {"alice": "active", "bram": "active", "chen": "active", "dana": "active", "eli": "active", "farah": "terminated", "gus": "active"}

ASSETS = [
    {"id": "A-001", "name": "LT-0412", "type": "laptop", "owner": "alice", "service": "endpoint", "serial": "C02XK1", "last_seen_days": 1},
    {"id": "A-002", "name": "LT-0413", "type": "laptop", "owner": "bram", "service": "endpoint", "serial": "C02XK2", "last_seen_days": 2},
    {"id": "A-003", "name": "LT-0377", "type": "laptop", "owner": "farah", "service": "endpoint", "serial": "C02XJ7", "last_seen_days": 41},
    {"id": "A-004", "name": "LT-0410", "type": "laptop", "owner": "chen", "service": "endpoint", "serial": "C02XK1", "last_seen_days": 3},
    {"id": "A-005", "name": "LT-0299", "type": "laptop", "owner": "eli", "service": "endpoint", "serial": "C02WQ9", "last_seen_days": 130},
    {"id": "A-006", "name": "PR-3F-01", "type": "printer", "owner": "", "service": "printing", "serial": "P-8841", "last_seen_days": 0},
    {"id": "A-007", "name": "vpn-gw-eu-1", "type": "server", "owner": "gus", "service": "vpn", "serial": "V-EU1", "last_seen_days": 0},
    {"id": "A-008", "name": "vpn-gw-us-1", "type": "server", "owner": "gus", "service": "vpn", "serial": "V-US1", "last_seen_days": 0},
    {"id": "A-009", "name": "jira-slack-hook", "type": "integration", "owner": "dana", "service": "slack", "serial": "INT-7", "last_seen_days": 0},
    {"id": "A-010", "name": "LT-0501", "type": "laptop", "owner": "", "service": "", "serial": "C02ZZ4", "last_seen_days": 12},
    {"id": "A-011", "name": "LT-0502", "type": "laptop", "owner": "", "service": "endpoint", "serial": "C02ZZ5", "last_seen_days": 0},
]
FIX_PRIORITY_NOTE = "Stock laptops LT-0501 and LT-0502 are unassigned and available."

HISTORY = [
    {"id": "SD-901", "summary": "VPN drops every hour", "service": "vpn", "type": "incident", "reporter": "bram", "hours_ago": 60, "status": "Open"},
    {"id": "SD-905", "summary": "Cannot connect to VPN from home", "service": "vpn", "type": "incident", "reporter": "chen", "hours_ago": 40, "status": "Open"},
    {"id": "SD-911", "summary": "VPN gateway unreachable", "service": "vpn", "type": "incident", "reporter": "eli", "hours_ago": 20, "status": "Open"},
    {"id": "SD-914", "summary": "Okta push notification late", "service": "sso", "type": "incident", "reporter": "alice", "hours_ago": 30, "status": "Open"},
    {"id": "SD-920", "summary": "Printer error on 2nd floor", "service": "printing", "type": "incident", "reporter": "dana", "hours_ago": 10, "status": "Resolved"},
]
