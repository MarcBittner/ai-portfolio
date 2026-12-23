"""Invented company: roster, role table, app directories and Macs."""

APPS = {"google": "Google Workspace", "slack": "Slack", "jira": "Jira"}
DOMAIN = "example.com"
MIN_MACOS = "15.2"

ROLES = {
    "Engineering": {"google": ["all-staff", "engineering"], "slack": ["general", "eng"], "jira": ["jira-software", "eng-projects"], "software": ["Chrome", "Slack", "Docker Desktop"]},
    "Sales": {"google": ["all-staff", "sales"], "slack": ["general", "sales"], "jira": ["jira-software"], "software": ["Chrome", "Slack", "Zoom"]},
    "Customer Success": {"google": ["all-staff", "support"], "slack": ["general", "customers"], "jira": ["jira-software", "support-queue"], "software": ["Chrome", "Slack", "Zoom"]},
    "People Ops": {"google": ["all-staff", "people"], "slack": ["general", "people"], "jira": ["jira-software"], "software": ["Chrome", "Slack"]},
}

ROSTER = [
    ("E101", "Ana Costa", "Customer Success", "active"),
    ("E102", "Marcus Lee", "Sales", "active"),
    ("E103", "Priya Nair", "Customer Success", "active"),
    ("E104", "Tom Becker", "Engineering", "active"),
    ("E105", "Lena Ortiz", "People Ops", "active"),
    ("E106", "Omar Haddad", "Sales", "terminated"),
]

EVENTS = {
    "hire": {"type": "employee.hired", "employee_id": "E107", "name": "Dana Reyes", "department": "Engineering"},
    "leave": {"type": "employee.terminated", "employee_id": "E102", "name": "Marcus Lee", "department": "Sales"},
    "move": {"type": "employee.department_changed", "employee_id": "E101", "name": "Ana Costa", "department": "Engineering"},
}


def email(name: str) -> str:
    return f"{name.lower().replace(' ', '.')}@{DOMAIN}"
