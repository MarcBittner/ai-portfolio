PEOPLE = [
    {"_id": "hana", "name": "Hana Ortiz", "role": "hr", "team": "People Ops", "manager": None},
    {"_id": "dev", "name": "Devon Park", "role": "manager", "team": "Support", "manager": None},
    {"_id": "mira", "name": "Mira Santos", "role": "manager", "team": "Field Ops", "manager": None},
    {"_id": "ana", "name": "Ana Reyes", "role": "employee", "team": "Support", "manager": "dev"},
    {"_id": "ben", "name": "Ben Cho", "role": "employee", "team": "Support", "manager": "dev"},
    {"_id": "cy", "name": "Cy Webb", "role": "employee", "team": "Support", "manager": "dev"},
    {"_id": "dee", "name": "Dee Lund", "role": "employee", "team": "Field Ops", "manager": "mira"},
    {"_id": "eli", "name": "Eli Roth", "role": "employee", "team": "Field Ops", "manager": "mira"},
    {"_id": "fay", "name": "Fay Adler", "role": "employee", "team": "Field Ops", "manager": "mira"},
]

CYCLE = {"_id": "2026-h1", "name": "2026 H1 review", "status": "open"}

GOALS = [
    ("ana", "Cut first-response time to under 4 hours", 40, 80),
    ("ana", "Write 10 help-centre articles", 30, 50),
    ("ben", "Close the escalation backlog", 50, 100),
    ("ben", "Mentor one new hire", 30, 30),
    ("cy", "Run the weekly triage review", 60, 20),
    ("dee", "Roll out the new site checklist", 60, 90),
    ("dee", "Reduce rework visits by 15%", 30, 60),
    ("eli", "Certify on the safety course", 40, 100),
    ("fay", "Own the vendor scorecard", 50, 10),
]

REVIEWS = [
    ("ana", {"rating": 4, "text": "Response times are down and the articles are getting read."},
     {"rating": 4, "text": "Strong half. Keep the article cadence."}),
    ("ben", {"rating": 5, "text": "Cleared the backlog and started mentoring."}, None),
    ("dee", {"rating": 3, "text": "Checklist is live at most sites; rework is trending down."}, None),
]
