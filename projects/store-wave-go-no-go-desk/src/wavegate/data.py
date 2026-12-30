"""One invented program: new checkout and inventory sync going out to stores."""

import datetime as dt

START = dt.date(2027, 1, 4)
TODAY = 30  # working day of the program
PILOT_PROMISE = 66  # working day the pilot go-live was promised for

# id, stream, name, owner, start-no-earlier-than, working days, waits on, vendor
MILESTONES = [
    ("design", "Architecture", "Integration design signed off", "Enterprise architecture", 0, 15, (), False),
    ("feed", "Data platform", "Sales and stock events in data platform", "Data engineering", 0, 24, ("design",), False),
    ("api", "Integration", "Inventory API", "Integration team", 0, 22, ("design",), False),
    ("pos", "Point of sale", "Checkout software update", "Register vendor", 0, 30, ("design",), True),
    ("forecast", "AI", "Demand forecast model in shadow mode", "Data science", 0, 12, ("feed",), False),
    ("devices", "Stores", "Handheld devices delivered to pilot stores", "Hardware vendor", 34, 14, (), True),
    ("e2e", "Testing", "End-to-end testing", "Quality lead", 0, 10, ("api", "pos", "feed"), False),
    ("uat", "Testing", "User acceptance testing with store staff", "Store operations", 0, 8, ("e2e", "devices"), False),
    ("training", "Change", "Store training and support guides", "Change lead", 0, 8, ("uat",), False),
    ("pilot", "Release", "Pilot go-live, 12 stores", "Program lead", 0, 1, ("uat", "training", "forecast"), False),
]

# Known on the day the desk opens: the register vendor has moved its date.
KNOWN_SLIPS = {"pos": 6}

# Recovery options: milestone -> days saved on its own length, or a link it no longer waits on.
RECOVERIES = {
    "overlap_training": {
        "name": "Train on the test build while acceptance testing runs",
        "cost": "Guides may need one revision after testing",
        "unlink": ("training", "uat"),
        "after": "e2e",
    },
    "second_shift": {
        "name": "Add a second test shift to end-to-end testing",
        "cost": "Two borrowed testers for two weeks",
        "shorten": ("e2e", 3),
    },
    "split_pos": {
        "name": "Vendor ships card payments first, loyalty in wave 2",
        "cost": "Pilot stores keep the old loyalty screen",
        "shorten": ("pos", 5),
    },
    "extra_data": {
        "name": "Add a data engineer to the event pipeline",
        "cost": "One contractor for a month",
        "shorten": ("feed", 4),
    },
}

# id, severity, area, what happens
DEFECTS = [
    ("D-101", "critical", "Checkout", "Returned items are not added back to store stock"),
    ("D-107", "critical", "Integration", "Inventory API drops updates when a register reconnects"),
    ("D-112", "major", "Devices", "Handheld shows yesterday's count after sleep"),
    ("D-118", "major", "Data", "Late sales events are counted twice"),
    ("D-121", "minor", "Checkout", "Receipt logo is off centre"),
]

UAT_TOTAL, UAT_PASSED = 120, 103
UAT_NEEDED = 95  # percent
CASES_BLOCKED = {"critical": 6, "major": 3, "minor": 1}  # test cases each open defect is failing

SIGNOFFS = [
    ("operations", "Store operations accepts the new closing steps"),
    ("finance", "Finance accepts the daily sales reconciliation"),
    ("security", "Security review of the payment path"),
    ("support", "Help desk has the runbook and an on-call rota"),
]
SIGNED_AT_START = ("security",)

WAVES = [("Pilot", 12, 0), ("Wave 1", 140, 25), ("Wave 2", 620, 60)]  # name, stores, working days after pilot
