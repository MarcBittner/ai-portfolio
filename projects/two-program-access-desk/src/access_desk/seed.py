"""Invented data for two companies, Kestrel and Tidewater, that merged."""

TODAY = "2026-12-21"

# id, name, company, team, HR status, last day
PEOPLE = [
    ("p01", "Ada Okafor", "Kestrel", "Engineering", "active", None),
    ("p02", "Ben Vale", "Kestrel", "Sales", "leaving", "2026-12-18"),
    ("p03", "Caro Lindqvist", "Kestrel", "Finance", "active", None),
    ("p04", "Dev Raman", "Tidewater", "Engineering", "active", None),
    ("p05", "Elif Aydin", "Tidewater", "Support", "leaving", "2026-12-11"),
    ("p06", "Finn Carter", "Tidewater", "Marketing", "active", None),
    ("p07", "Gita Moreau", "Kestrel", "Support", "active", None),
    ("p08", "Hugo Brandt", "Tidewater", "Sales", "active", None),
]

# id, person, app, side, role, MFA, days since sign-in
ACCOUNTS = [
    ("a01", "p01", "Google Workspace", "Kestrel", "Super admin", True, 1),
    ("a02", "p01", "Code hosting", "Tidewater", "Owner", True, 2),
    ("a03", "p02", "Google Workspace", "Kestrel", "User", True, 3),
    ("a04", "p02", "CRM", "Kestrel", "Admin", True, 2),
    ("a05", "p02", "Chat", "Kestrel", "Member", True, 3),
    ("a06", "p03", "Google Workspace", "Kestrel", "User", True, 1),
    ("a07", "p03", "Payroll", "Tidewater", "Admin", False, 5),
    ("a08", "p04", "Google Workspace", "Tidewater", "Super admin", True, 1),
    ("a09", "p04", "Cloud console", "Tidewater", "Admin", True, 1),
    ("a10", "p05", "Google Workspace", "Tidewater", "User", True, 4),
    ("a11", "p05", "Help desk", "Tidewater", "Agent", True, 4),
    ("a12", "p05", "Vendor portal", "Tidewater", "User", False, 12),
    ("a13", "p06", "Google Workspace", "Tidewater", "User", True, 2),
    ("a14", "p06", "CRM", "Kestrel", "Member", True, 140),
    ("a15", "p07", "Help desk", "Kestrel", "Agent", True, 1),
    ("a16", "p07", "Help desk", "Tidewater", "Admin", True, 96),
    ("a17", "p08", "Google Workspace", "Tidewater", "User", False, 2),
    ("a18", "p08", "CRM", "Kestrel", "Member", True, 1),
]

# Roles approved on an access request. Admin roles outside this set have no approval on file.
APPROVED_ADMINS = {"a01", "a02", "a08", "a09"}

# Apps with no admin API: a person removes the seat and records what they did.
MANUAL_APPS = {"Vendor portal"}

# id, person, model, FileVault, macOS, screen lock minutes
MACS = [
    ("m01", "p01", "MacBook Pro 14", True, "26.2", 5),
    ("m02", "p02", "MacBook Air 13", True, "26.2", 5),
    ("m03", "p03", "MacBook Air 15", True, "26.1", 10),
    ("m04", "p04", "MacBook Pro 16", True, "26.2", 5),
    ("m05", "p05", "MacBook Air 13", True, "26.2", 5),
    ("m06", "p06", "MacBook Pro 14", False, "15.6", 30),
    ("m07", "p07", "MacBook Air 13", True, "26.2", 5),
    ("m08", "p08", "MacBook Pro 14", True, "26.2", 5),
]
MIN_MACOS = (26, 1)
MAX_LOCK_MINUTES = 15

# id, name, SOC 2 criterion, Kestrel control id, Tidewater control id, owner, test
CONTROLS = [
    ("C1", "Leavers lose access", "CC6.3", "KS-AC-03", "TW-11", "IT", "leavers"),
    ("C2", "Sign-in needs a second factor", "CC6.1", "KS-AC-01", "TW-07", "IT", "mfa"),
    ("C3", "Admin roles are approved", "CC6.2", "KS-AC-02", "TW-09", "Security", "admins"),
    ("C4", "Access is reviewed each quarter", "CC6.2", "KS-AC-05", "TW-10", "IT", "review"),
    ("C5", "Laptops are encrypted, patched and lock", "CC6.8", "KS-EP-01", "TW-21", "IT", "macs"),
    ("C6", "Staff accept the security policy", "CC1.4", "KS-HR-02", "TW-02", "People Operations", "policy"),
    ("C7", "Security training is current", "CC1.4", "KS-HR-03", "TW-03", "People Operations", "training"),
]

# person ids who have not yet done each one
POLICY_PENDING = {"p06", "p08"}
TRAINING_PENDING: set[str] = set()
