"""Every number here is made up for this demo. No real company."""

YEARS = 3
STAFF_PER_YEAR = 4.0
LIMIT = 200_000
BUDGET = 1_300_000
BUDGET_MAX = 20_000_000

# Ranges are (lowest, most likely, highest). tef: attempts a year; vuln: share of attempts that cause a loss;
# primary: cost of one loss to the company itself; slef: share of losses that also bring outside costs; secondary: those costs.
RISKS = [
    {"id": "vendor", "name": "A vendor's remote access to line equipment is misused",
     "tef": (0.5, 1.5, 4), "vuln": (0.15, 0.3, 0.5), "primary": (200_000, 600_000, 2_500_000),
     "slef": (0.2, 0.35, 0.6), "secondary": (100_000, 400_000, 1_500_000)},
    {"id": "ransom", "name": "Ransomware stops billing",
     "tef": (0.5, 1, 3), "vuln": (0.1, 0.25, 0.5), "primary": (400_000, 1_200_000, 4_000_000),
     "slef": (0.2, 0.4, 0.7), "secondary": (100_000, 500_000, 2_000_000)},
    {"id": "setup", "name": "The system that switches on customers' service is down",
     "tef": (0.5, 1.5, 4), "vuln": (0.1, 0.2, 0.45), "primary": (100_000, 350_000, 1_500_000),
     "slef": (0.1, 0.2, 0.4), "secondary": (50_000, 200_000, 800_000)},
    {"id": "data", "name": "Customer records are stolen",
     "tef": (1, 2, 5), "vuln": (0.05, 0.15, 0.3), "primary": (200_000, 600_000, 2_000_000),
     "slef": (0.5, 0.7, 0.9), "secondary": (500_000, 1_500_000, 6_000_000)},
    {"id": "router", "name": "Customers' home routers are taken over",
     "tef": (1, 3, 6), "vuln": (0.1, 0.25, 0.45), "primary": (50_000, 200_000, 800_000),
     "slef": (0.1, 0.25, 0.5), "secondary": (50_000, 200_000, 1_000_000)},
    {"id": "mgmt", "name": "The network used to manage equipment is cut off",
     "tef": (0.1, 0.3, 1), "vuln": (0.1, 0.2, 0.4), "primary": (500_000, 2_000_000, 8_000_000),
     "slef": (0.2, 0.4, 0.7), "secondary": (200_000, 1_000_000, 4_000_000)},
]

# effects: (risk, factor, multiplier). factor "vuln" = fewer attempts succeed; "size" = each loss costs less.
PROJECTS = [
    {"id": "inventory", "name": "List every device and who can reach it", "cost": 220_000, "staff": 1.0, "needs": [],
     "effects": [("vendor", "vuln", 0.95), ("router", "vuln", 0.95), ("mgmt", "vuln", 0.95)]},
    {"id": "vendor-door", "name": "One guarded entry for vendors, with a second sign-in step", "cost": 450_000, "staff": 1.5,
     "needs": ["inventory"], "effects": [("vendor", "vuln", 0.35), ("mgmt", "vuln", 0.8)]},
    {"id": "backups", "name": "Billing backups that ransomware cannot reach", "cost": 380_000, "staff": 1.0, "needs": [],
     "effects": [("ransom", "size", 0.45), ("setup", "size", 0.85)]},
    {"id": "split", "name": "Separate the management network from office computers", "cost": 700_000, "staff": 2.0,
     "needs": ["inventory"], "effects": [("mgmt", "vuln", 0.45), ("vendor", "size", 0.7), ("ransom", "vuln", 0.85)]},
    {"id": "standby", "name": "A standby copy of the service switch-on system", "cost": 520_000, "staff": 1.0, "needs": [],
     "effects": [("setup", "size", 0.35)]},
    {"id": "signin", "name": "Second sign-in step for all staff", "cost": 260_000, "staff": 0.8, "needs": [],
     "effects": [("data", "vuln", 0.6), ("ransom", "vuln", 0.65)]},
    {"id": "records", "name": "Encrypt customer records and limit who can copy them", "cost": 480_000, "staff": 1.2,
     "needs": ["signin"], "effects": [("data", "vuln", 0.7), ("data", "size", 0.6)]},
    {"id": "updates", "name": "Automatic updates for customers' home routers", "cost": 600_000, "staff": 1.5,
     "needs": ["inventory"], "effects": [("router", "vuln", 0.35)]},
    {"id": "watch", "name": "Bought service that watches for break-ins day and night", "cost": 650_000, "staff": 0.5,
     "needs": ["inventory"], "effects": [("vendor", "size", 0.75), ("ransom", "size", 0.75), ("data", "size", 0.8), ("mgmt", "size", 0.85)]},
    {"id": "second-path", "name": "A second, separate way to reach remote sites", "cost": 560_000, "staff": 1.0,
     "needs": ["split"], "effects": [("mgmt", "size", 0.45)]},
]
