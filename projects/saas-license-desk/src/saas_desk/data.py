"""Synthetic tenant: HR roster and per-app seat exports."""
from __future__ import annotations

from datetime import date

TODAY = date(2026, 12, 18)

ROSTER = [
    # id, name, dept, role, status, end_date
    ("e01", "Ana Ruiz", "Operations", "VP Business Operations", "active", None),
    ("e02", "Ben Okafor", "Engineering", "Software Engineer", "active", None),
    ("e03", "Cleo Lang", "Engineering", "Software Engineer", "active", None),
    ("e04", "Dev Patel", "Sales", "Account Executive", "active", None),
    ("e05", "Eli Stone", "Sales", "Account Executive", "terminated", "2026-10-02"),
    ("e06", "Fay Kim", "Field Ops", "Install Lead", "active", None),
    ("e07", "Gus Moreno", "Field Ops", "Install Technician", "active", None),
    ("e08", "Hana Sato", "Finance", "Controller", "active", None),
    ("e09", "Ivo Novak", "Marketing", "Designer", "terminated", "2026-08-14"),
    ("e10", "Jo Barnes", "Customer Success", "Support Specialist", "active", None),
    ("e11", "Kai Dunn", "Customer Success", "Support Specialist", "leave", None),
    ("e12", "Lia Moss", "Engineering", "Firmware Engineer", "active", None),
    ("e13", "Max Cole", "Sales", "Sales Development", "active", None),
    ("e14", "Nia Park", "Marketing", "Marketing Manager", "active", None),
    ("e15", "Omar Reed", "Field Ops", "Install Technician", "terminated", "2026-11-20"),
    ("e16", "Pia Wong", "Operations", "Project Coordinator", "active", None),
    ("e17", "Quin Hale", "Engineering", "Data Engineer", "active", None),
    ("e18", "Rae Tran", "Finance", "Accounts Payable", "active", None),
]

# app -> category, owner, billing tier, price per seat per month, purchased seats, mfa enforced
APPS = {
    "Google Workspace": ("Identity & email", "e01", "Business Plus", 22.0, 18, True),
    "Slack": ("Chat", "e01", "Pro", 8.75, 18, True),
    "Zoom": ("Video", None, "Pro", 15.99, 8, False),
    "Microsoft Teams": ("Video", None, "Business Basic", 6.0, 6, False),
    "Salesforce": ("CRM", "e04", "Enterprise", 165.0, 4, True),
    "QuickBooks Online": ("Finance", "e08", "Advanced", 100.0, 3, True),
    "Figma": ("Design", "e14", "Professional", 15.0, 4, False),
    "GitHub": ("Engineering", "e02", "Team", 4.0, 5, True),
    "Jira": ("Work tracking", "e02", "Standard", 8.15, 8, True),
    "Asana": ("Work tracking", None, "Starter", 10.99, 10, False),
    "1Password": ("Security", "e01", "Business", 7.99, 18, True),
    "Jamf": ("Device management", "e01", "Pro", 4.0, 18, True),
}

# (app, employee) -> last login (ISO date) and seat role
SEATS: list[tuple[str, str, str, str]] = []


def _s(app: str, emps: str, last: str, role: str = "member") -> None:
    for e in emps.split():
        SEATS.append((app, e, last, role))


_s("Google Workspace", "e01 e02 e03 e04 e06 e07 e08 e10 e11 e12 e13 e14 e16 e17 e18", "2026-12-17")
_s("Google Workspace", "e05 e15", "2026-12-02")
_s("Google Workspace", "e09", "2026-08-14")
_s("Slack", "e01 e02 e03 e04 e06 e08 e10 e12 e13 e14 e16 e17 e18", "2026-12-17")
_s("Slack", "e05", "2026-10-03")
_s("Slack", "e09", "2026-08-12")
_s("Slack", "e11", "2026-10-30")
_s("Zoom", "e01 e04 e13 e14 e10", "2026-12-16")
_s("Zoom", "e05 e09", "2026-07-01")
_s("Zoom", "e16 e08", "2026-09-01")
_s("Microsoft Teams", "e06 e07 e16", "2026-11-25")
_s("Microsoft Teams", "e01 e08", "2026-04-02")
_s("Salesforce", "e04 e13", "2026-12-17")
_s("Salesforce", "e05", "2026-10-02", "admin")
_s("Salesforce", "e14", "2026-07-20")
_s("Salesforce", "e01", "2026-12-10", "admin")
_s("QuickBooks Online", "e08 e18", "2026-12-17")
_s("QuickBooks Online", "e09", "2026-06-02")
_s("Figma", "e14", "2026-12-15")
_s("Figma", "e09", "2026-08-13", "admin")
_s("Figma", "e12 e02 e03", "2026-05-12")
_s("GitHub", "e02 e03 e12 e17", "2026-12-17")
_s("GitHub", "e15", "2026-09-30")
_s("Jira", "e02 e03 e12 e17 e16 e01", "2026-12-16")
_s("Jira", "e10 e06", "2026-10-02")
_s("Asana", "e06 e07 e16 e14", "2026-12-12")
_s("Asana", "e15", "2026-11-18")
_s("Asana", "e05 e13 e17 e10 e18 e08", "2026-02-10")
_s("1Password", "e01 e02 e03 e04 e06 e08 e10 e12 e13 e14 e16 e17 e18", "2026-12-17")
_s("1Password", "e05", "2026-10-01")
_s("Jamf", "e01 e02 e03 e04 e06 e08 e10 e12 e13 e14 e16 e17 e18", "2026-12-17")

NEW_HIRE_STACKS = {
    "Software Engineer": ["Google Workspace", "Slack", "1Password", "Jamf", "GitHub", "Jira", "Zoom"],
    "Account Executive": ["Google Workspace", "Slack", "1Password", "Jamf", "Salesforce", "Zoom"],
    "Install Technician": ["Google Workspace", "Slack", "1Password", "Asana"],
    "Designer": ["Google Workspace", "Slack", "1Password", "Jamf", "Figma", "Asana", "Zoom"],
    "Accounts Payable": ["Google Workspace", "Slack", "1Password", "QuickBooks Online"],
}
