"""Invented data for an invented 18-person online clothing shop."""

PEOPLE = [  # id, name, team, status
    ("p1", "Ana Ruiz", "Operations", "active"), ("p2", "Ben Cole", "Marketing", "active"),
    ("p3", "Cleo Park", "Finance", "active"), ("p4", "Dev Shah", "Ecommerce", "leaving"),
    ("p5", "Ema Lund", "Customer care", "active"), ("p6", "Finn Moss", "Warehouse", "leaving"),
    ("p7", "Gia Sol", "Merchandising", "active"), ("p8", "Hugo Tan", "Design", "active"),
]

# Apps where removing a person takes hands: a shared password or no admin API.
MANUAL_APPS = {"Marketplace seller": "shared login, change the password", "3PL portal": "no admin API, remove the user there"}

ACCOUNTS = [  # id, person, app, role, mfa, idle_days, approved_admin
    ("a01", "p4", "Google Workspace", "Member", True, 1, False), ("a02", "p4", "Slack", "Member", True, 0, False),
    ("a03", "p4", "Shopify", "Admin", False, 2, False), ("a04", "p4", "Marketplace seller", "Shared login", False, 3, False),
    ("a05", "p4", "Claude", "Member", True, 1, False), ("a06", "p6", "Google Workspace", "Member", False, 4, False),
    ("a07", "p6", "Slack", "Member", False, 4, False), ("a08", "p6", "3PL portal", "User", False, 9, False),
    ("a09", "p1", "Google Workspace", "Admin", True, 0, True), ("a10", "p1", "3PL portal", "Admin", False, 1, True),
    ("a11", "p2", "Shopify", "Admin", True, 40, False), ("a12", "p2", "Ad analytics", "Admin", True, 2, False),
    ("a13", "p3", "Accounting", "Admin", True, 1, True), ("a14", "p3", "Design suite", "Member", True, 120, False),
    ("a15", "p5", "Help desk", "Agent", False, 0, False), ("a16", "p5", "Marketplace seller", "Shared login", False, 1, False),
    ("a17", "p7", "Inventory", "Member", True, 75, False), ("a18", "p7", "Shopify", "Staff", True, 1, False),
    ("a19", "p8", "Design suite", "Member", True, 0, False), ("a20", "p8", "Slack", "Admin", True, 3, False),
]

# app: seats paid, seats in use, dollars per seat a month
LICENSES = {
    "Google Workspace": (22, 18, 14), "Slack": (24, 18, 9), "Claude": (12, 9, 30), "Design suite": (6, 3, 55),
    "Help desk": (5, 3, 25), "Ad analytics": (4, 2, 60),
}

DEVICES = (19, 15, 16)  # total, enrolled in MDM, patched

TICKETS = [  # text, hours open, closed
    ("Wi-Fi drops in the packing area", 30, True),
    ("Need access to the finance dashboard for month end", 26, False),
    ("Phishing email pretending to be the owner asking for gift cards", 2, False),
    ("Label printer will not connect", 5, False),
    ("How do I share a calendar with a contractor?", 80, True),
]

SAMPLE_TICKET = ("A customer (jo@example.com) says card 4111 1111 1111 1111 was charged twice. "
                 "I also clicked a link in an email and typed my password: hunter2!")
