"""Invented sample ideas for an invented government contractor."""

BUDGET = 120_000

FIELDS = ("key", "title", "area", "cui", "place", "mfa", "logging", "review", "hours", "rate", "build", "run")

# hours: saved a month. rate: cost of one hour. build: one-time cost. run: yearly cost.
SEED = [
    ("tickets", "Sort and route help desk tickets", "Enterprise IT", False, "enclave", True, True, True, 90, 55, 18000, 6000),
    ("access", "Quarterly access review evidence", "Security", True, "enclave", True, True, True, 60, 75, 30000, 4000),
    ("proposal", "First draft of proposal compliance matrix", "Proposals", True, "commercial", True, True, True, 110, 95, 40000, 18000),
    ("onboard", "New hire account setup", "Enterprise IT", False, "enclave", True, True, True, 45, 55, 22000, 3000),
    ("deliver", "Monthly contract status report from tickets", "Contract delivery", True, "enclave", True, False, True, 70, 80, 24000, 5000),
    ("notes", "Meeting notes by an outside AI service", "Program office", True, "outside", True, False, False, 50, 85, 4000, 12000),
    ("timecard", "Timecard exception reminders", "Corporate services", False, "commercial", True, True, True, 30, 45, 9000, 2000),
    ("search", "Search across past performance write-ups", "Proposals", False, "enclave", True, True, True, 25, 95, 55000, 15000),
]
