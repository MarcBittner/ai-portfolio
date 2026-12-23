"""The invented request queue and the four-person team that works it."""

TEAM = [
    {"name": "Priya", "role": "analyst", "days": 8},
    {"name": "Sam", "role": "analyst", "days": 8},
    {"name": "Jordan", "role": "senior engineer", "days": 8},
    {"name": "Riley", "role": "engineer", "days": 8},
]

FIELDS = ("id", "team", "title", "decision", "due_days", "value_usd", "effort_days", "skill", "shape", "learner_level")
ROWS = [
    ("R-01", "Sales", "Which renewals in the next 90 days are slipping?", "Who the account owners call this week",
     7, 170000, 5, "analyst", "watch", False),
    ("R-02", "Sales", "One pipeline view leaders trust on Monday", "Where to move reps next quarter",
     14, 300000, 6, "analyst", "watch", False),
    ("R-03", "Customer Success", "Email me when a customer's learners stop finishing lessons",
     "Which customers get a check-in", 21, 260000, 4, "engineer", "repeat", False),
    ("R-04", "Customer Success", "Summarise open support tickets before each renewal call",
     "What to fix before asking for the renewal", 30, 180000, 5, "analyst", "text", True),
    ("R-05", "Product", "Do learners who fail a skill check come back?", "Whether to build a retry lesson",
     30, 150000, 4, "analyst", "question", True),
    ("R-06", "Product", "Course completion by trade and by device", "Which courses get reworked first",
     45, 90000, 6, "analyst", "watch", False),
    ("R-07", "Marketing", "Which campaigns bring accounts that renew?", "Next quarter's campaign spend",
     45, 120000, 7, "analyst", "question", False),
    ("R-08", "Marketing", "Rebuild the webinar attendee export every Friday", "Follow-up list for Sales",
     10, 30000, 2, "engineer", "repeat", False),
    ("R-09", "Growth", "Where do trial users stop before buying seats?", "Which trial step to change",
     21, 200000, 5, "analyst", "question", False),
    ("R-10", "Growth", "Live dashboard of today's trial sign-ups", "",
     60, 15000, 5, "engineer", "watch", False),
    ("R-11", "Sales", "Move billing history into the warehouse", "Lets every revenue question use one source",
     30, 250000, 7, "senior engineer", "repeat", False),
    ("R-12", "Product", "Fix late nightly loads of lesson events", "Morning numbers can be trusted",
     7, 160000, 4, "senior engineer", "repeat", False),
    ("R-13", "Customer Success", "A health score for every account, all signals", "How to split accounts between CSMs",
     60, 140000, 12, "engineer", "watch", False),
]


def seed() -> list[dict]:
    return [dict(zip(FIELDS, r)) for r in ROWS]
