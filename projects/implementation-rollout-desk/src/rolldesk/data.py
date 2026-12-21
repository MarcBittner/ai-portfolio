from __future__ import annotations

from datetime import date

TODAY = date(2026, 12, 15)

BASELINE_ITEMS = ["log template", "lab module", "visual descriptions", "permissions", "data migration"]

IMPLEMENTATIONS = [
    {
        "id": "dot-enterprise",
        "customer": "State DOT, statewide rollout",
        "kind": "Enterprise",
        "champion": "Dana R., materials engineer",
        "go_live": "2027-02-12",
        "budget_hours": 220,
        "used_hours": 131,
        "milestones": [
            {"name": "Kickoff and goals", "due": "2026-11-02", "done": "2026-11-02"},
            {"name": "Log templates configured", "due": "2026-11-30", "done": "2026-12-04"},
            {"name": "Lab modules (ASTM) configured", "due": "2026-12-18", "done": None},
            {"name": "Legacy import validated", "due": "2026-12-22", "done": None},
            {"name": "Champion training", "due": "2027-01-20", "done": None},
            {"name": "Go-live", "due": "2027-02-12", "done": None},
        ],
        "config": ["log template", "lab module", "visual descriptions", "permissions", "data migration", "district roll-up report", "SSO"],
        "blockers": ["Waiting on the customer's lab test list (asked 2026-12-01)"],
    },
    {
        "id": "firm-quickstart",
        "customer": "Regional geotechnical firm, 12 seats",
        "kind": "Quickstart",
        "champion": "Priya N., senior geotechnical engineer",
        "go_live": "2026-12-23",
        "budget_hours": 40,
        "used_hours": 36,
        "milestones": [
            {"name": "Kickoff and goals", "due": "2026-12-01", "done": "2026-12-01"},
            {"name": "Log template configured", "due": "2026-12-08", "done": "2026-12-08"},
            {"name": "Excel import validated", "due": "2026-12-14", "done": "2026-12-15"},
            {"name": "Champion training", "due": "2026-12-18", "done": None},
            {"name": "Go-live", "due": "2026-12-23", "done": None},
        ],
        "config": ["log template", "visual descriptions", "permissions", "data migration", "custom CSV export"],
        "blockers": [],
    },
    {
        "id": "consultancy-ags",
        "customer": "Infrastructure consultancy, 60 seats",
        "kind": "Enterprise",
        "champion": "Marcus T., geo-data manager",
        "go_live": "2027-01-29",
        "budget_hours": 160,
        "used_hours": 58,
        "milestones": [
            {"name": "Kickoff and goals", "due": "2026-11-23", "done": "2026-11-23"},
            {"name": "Log templates configured", "due": "2026-12-11", "done": None},
            {"name": "AGS import validated", "due": "2026-12-23", "done": None},
            {"name": "Permissions model signed off", "due": "2027-01-08", "done": None},
            {"name": "Champion training", "due": "2027-01-15", "done": None},
            {"name": "Go-live", "due": "2027-01-29", "done": None},
        ],
        "config": ["log template", "lab module", "visual descriptions", "permissions", "data migration"],
        "blockers": ["Log template sign-off overdue; customer reviewer on leave until 2026-12-17"],
    },
    {
        "id": "dot-hypercare",
        "customer": "County DOT, post go-live",
        "kind": "Quickstart",
        "champion": "Lee W., county materials lab",
        "go_live": "2026-12-01",
        "budget_hours": 60,
        "used_hours": 52,
        "milestones": [
            {"name": "Kickoff and goals", "due": "2026-10-19", "done": "2026-10-19"},
            {"name": "Log template configured", "due": "2026-11-06", "done": "2026-11-06"},
            {"name": "Champion training", "due": "2026-11-20", "done": "2026-11-20"},
            {"name": "Go-live", "due": "2026-12-01", "done": "2026-12-01"},
            {"name": "Hypercare handoff to Support", "due": "2026-12-15", "done": None},
        ],
        "config": ["log template", "permissions", "data migration"],
        "blockers": [],
    },
]

LITHOLOGY_STANDARD = {
    "CLAY": "Clay", "SILT": "Silt", "SAND": "Sand", "GRVL": "Gravel", "PEAT": "Peat", "TOPS": "Topsoil", "MADE": "Made ground",
}

SAMPLE_AGS = '''"GROUP","LOCA"
"HEADING","LOCA_ID","LOCA_TYPE","LOCA_FDEP"
"UNIT","","","m"
"TYPE","ID","PA","2DP"
"DATA","BH01","CP","12.50"
"DATA","BH02","CP","8.00"
"DATA","BH02","CP","8.00"
"DATA","BH03","CP",""
"GROUP","GEOL"
"HEADING","LOCA_ID","GEOL_TOP","GEOL_BASE","GEOL_LEG","GEOL_DESC"
"UNIT","","m","m","",""
"TYPE","ID","2DP","2DP","PA","X"
"DATA","BH01","0.00","1.20","TOPS","Dark brown topsoil"
"DATA","BH01","1.20","6.50","CLAY","Firm brown CLAY"
"DATA","BH01","6.50","12.50","GRAV","Dense sandy GRAVEL"
"DATA","BH02","0.00","3.00","SAND","Loose fine SAND"
"DATA","BH02","3.00","2.00","SILT","Soft grey SILT"
"DATA","BH09","0.00","4.00","CLAY","Stiff CLAY"
'''
