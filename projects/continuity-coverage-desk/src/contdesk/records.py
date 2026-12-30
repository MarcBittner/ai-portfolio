"""Made-up team, systems, vendors and test findings. No real organisation."""
from datetime import date

TODAY = date(2026, 3, 2)

PEOPLE = {"ana": "Ana (IT lead)", "ben": "Ben (systems)", "cleo": "Cleo (support)", "dev": "Dev (network)"}

# id, name, primary, backup, others who can run it, months between recovery tests, last test, runbook
SYSTEMS = [
    ("idp", "Okta sign-in", "ana", None, (), 6, date(2025, 11, 12), True),
    ("m365", "Microsoft 365 mail and files", "ben", "ana", ("ana",), 6, date(2025, 6, 20), True),
    ("intune", "Intune device management", "ben", "cleo", (), 12, date(2025, 9, 3), False),
    ("azure", "Azure servers and backups", "ana", "ben", ("ben",), 3, date(2025, 10, 1), True),
    ("cases", "Case records system (health data)", "ben", None, (), 6, None, False),
    ("network", "Office network, two sites", "dev", None, (), 12, date(2025, 5, 14), True),
    ("phones", "Phones and help line", "cleo", "dev", ("dev",), 12, date(2025, 12, 8), True),
    ("finance", "Finance and payroll sign-off", "ana", "cleo", ("cleo",), 12, date(2025, 4, 2), True),
]

# id, vendor, service, handles health data, agreement (BAA) signed, contract renews
VENDORS = [
    ("cloudcase", "Case records host", "cases", True, False, date(2026, 8, 31)),
    ("msp", "Managed network provider", "network", True, True, date(2026, 4, 15)),
    ("shredco", "Device repair and disposal", "intune", True, False, date(2026, 11, 1)),
    ("dialtone", "Phone carrier", "phones", False, False, date(2026, 3, 31)),
]

# id, what was found, system, severity, fix due, fixer
FINDINGS = [
    ("pt-1", "Old sign-in method still allows login without a second factor", "idp", "high", date(2026, 2, 13), "ana"),
    ("pt-2", "Office guest Wi-Fi can reach a printer on the staff network", "network", "medium", date(2026, 3, 20), "dev"),
    ("pt-3", "Backup account has more rights than it needs", "azure", "high", date(2026, 2, 27), "ben"),
]

# id, what is reviewed, system, months between reviews, last done
REVIEWS = [
    ("rev-priv", "Administrator and emergency accounts", "idp", 3, date(2025, 10, 6)),
    ("rev-users", "All staff access to case records", "cases", 6, date(2025, 12, 15)),
    ("rev-logs", "Sign-in and system log review", "m365", 1, date(2026, 1, 9)),
]
