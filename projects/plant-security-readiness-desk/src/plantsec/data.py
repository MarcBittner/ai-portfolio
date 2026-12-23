"""Invented plant: zones, connections, program evidence, milestones and team."""

ZONES = {
    "internet": "Outside the company",
    "corp": "Corporate IT",
    "cloud": "Cloud",
    "eng": "Engineering design",
    "mfg": "Manufacturing execution",
    "ot": "Plant floor controllers",
    "safety": "Safety systems",
    "restricted": "Restricted (classified) enclave",
}

CONTROLS = {
    "mfa": "Multi-factor sign-in",
    "jump_host": "Brokered through a jump host",
    "time_limit": "Access expires by itself",
    "allow_list": "Firewall allows only this",
    "logged": "Logged and monitored",
    "encrypted": "Encrypted",
    "one_way": "One-way hardware gateway",
    "media_scan": "Media scanned at a kiosk",
}

FLOWS = [
    ("f1", "Machine tool vendor maintenance", "internet", "ot", "network", ["encrypted", "logged"]),
    ("f2", "Plant historian feeds production reports", "ot", "corp", "network", ["allow_list", "logged"]),
    ("f3", "Design files to the restricted enclave", "eng", "restricted", "network", ["mfa", "encrypted", "logged"]),
    ("f4", "Safety system alarms to the control room screens", "safety", "ot", "network",
     ["one_way", "allow_list", "logged"]),
    ("f5", "Work orders released to the floor", "mfg", "ot", "network",
     ["jump_host", "mfa", "time_limit", "allow_list", "logged"]),
    ("f6", "Staff sign-in to cloud services", "corp", "cloud", "network",
     ["mfa", "encrypted", "allow_list", "logged"]),
    ("f7", "Controller program updates on a USB stick", "eng", "ot", "media", []),
    ("f8", "Engineering simulation jobs in the cloud", "eng", "cloud", "network", ["mfa", "encrypted", "logged"]),
]

EVIDENCE = {
    "inventory": ("Inventory of every controller, workstation and firmware version", "800-171 3.4.1", "ot", 4, True),
    "allowlist_apps": ("Only approved software runs on plant workstations", "800-171 3.4.8", "ot", 5, False),
    "vuln": ("Vulnerability review that is safe for running equipment", "800-171 3.11.2", "ot", 3, False),
    "restore": ("Controller programs restored from backup in a drill", "NIST SP 800-82", "ot", 3, False),
    "exercise": ("Incident exercise with plant operators", "800-171 3.6.3", "detect", 2, False),
    "response": ("Incident response plan with a 24/7 on-call path", "800-171 3.6.1", "detect", 3, True),
    "access_review": ("Privileged accounts reviewed and shared logins removed", "800-171 3.1.5", "iam", 4, False),
    "offboarding": ("Access removed the day someone leaves", "800-171 3.9.2", "iam", 2, True),
    "ssp": ("System security plan written and assessed", "800-171 3.12.4", "grc", 8, False),
    "screening": ("People screened before they reach controlled information", "800-171 3.9.1", "grc", 2, True),
    "clearance_plan": ("Security plan for classified information filed with the regulator",
                       "10 CFR Part 95", "grc", 10, False),
}

ROLES = {
    "ot": "Operational technology security",
    "iam": "Identity and access",
    "detect": "Detection and incident response",
    "grc": "Governance, risk and compliance",
    "arch": "Security architecture",
}

TEAM = {"ot": 0, "iam": 1, "detect": 0, "grc": 0, "arch": 1}

MILESTONES = [
    {"id": "cui", "name": "Start controlled government work", "weeks": 16, "basis": "NIST SP 800-171",
     "zones": ["corp", "cloud", "eng"], "evidence": ["ssp", "access_review", "offboarding", "screening", "response"]},
    {"id": "production", "name": "First production run", "weeks": 26, "basis": "NIST SP 800-82 and 800-171",
     "zones": ["mfg", "ot", "safety"],
     "evidence": ["inventory", "allowlist_apps", "vuln", "restore", "exercise", "response", "access_review"]},
    {"id": "classified", "name": "Classified information on site", "weeks": 39, "basis": "10 CFR Part 95",
     "zones": ["restricted"], "evidence": ["clearance_plan", "ssp", "screening"]},
]
