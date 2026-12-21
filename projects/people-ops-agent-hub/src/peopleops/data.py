"""Synthetic, fictional People data shaped like an ATS, an onboarding academy and a time-off tool."""

TODAY = "2026-12-14"

ROLE = {"title": "Backend engineer", "must": ["python", "sql", "rest"], "nice": ["kubernetes", "webhooks"], "min_years": 3}

# decision = what the hiring manager really decided; verified = CV states a measurable outcome
CANDIDATES = [
    {"id": "c01", "name": "Ana Torres", "skills": ["python", "sql", "rest", "webhooks"], "years": 5, "people_tech_years": 2, "verified": True, "decision": "hired", "salary_expectation": 78000, "interview_notes": "Strong on integrations; asked about SOC 2 scope."},
    {"id": "c02", "name": "Bruno Silva", "skills": ["python", "sql", "rest", "kubernetes"], "years": 8, "people_tech_years": 0, "verified": True, "decision": "hired", "salary_expectation": 90000, "interview_notes": "Owned a billing sync; calm under incidents."},
    {"id": "c03", "name": "Carla Mendez", "skills": ["python", "sql", "rest", "kubernetes", "webhooks"], "years": 12, "people_tech_years": 0, "verified": False, "decision": "rejected", "salary_expectation": 120000, "interview_notes": "Could not explain any project she listed."},
    {"id": "c04", "name": "Diego Paz", "skills": ["python", "rest"], "years": 4, "people_tech_years": 1, "verified": True, "decision": "hired", "salary_expectation": 64000, "interview_notes": "Learns fast; built the HR team's Slack bot."},
    {"id": "c05", "name": "Elena Ruiz", "skills": ["java", "sql", "rest"], "years": 6, "people_tech_years": 0, "verified": True, "decision": "rejected", "salary_expectation": 85000, "interview_notes": "No Python or scripting in recent roles."},
    {"id": "c06", "name": "Fabio Costa", "skills": ["python", "sql", "rest", "kubernetes", "webhooks"], "years": 10, "people_tech_years": 0, "verified": False, "decision": "rejected", "salary_expectation": 110000, "interview_notes": "Keyword-heavy CV; no outcomes."},
    {"id": "c07", "name": "Gala Ortiz", "skills": ["python", "sql", "rest", "webhooks"], "years": 3, "people_tech_years": 3, "verified": True, "decision": "hired", "salary_expectation": 60000, "interview_notes": "Ran an HRIS migration end to end."},
    {"id": "c08", "name": "Hugo Lima", "skills": ["javascript", "rest"], "years": 2, "people_tech_years": 0, "verified": False, "decision": "rejected", "salary_expectation": 40000, "interview_notes": "Front-end only."},
    {"id": "c09", "name": "Iris Vega", "skills": ["python", "sql", "rest"], "years": 3, "people_tech_years": 1, "verified": True, "decision": "hired", "salary_expectation": 62000, "interview_notes": "Clear writer; documented every integration."},
    {"id": "c10", "name": "Joel Rios", "skills": ["python", "sql", "rest", "kubernetes"], "years": 9, "people_tech_years": 0, "verified": False, "decision": "rejected", "salary_expectation": 105000, "interview_notes": "Left three roles inside a year."},
    {"id": "c11", "name": "Karen Soto", "skills": ["python", "sql"], "years": 3, "people_tech_years": 2, "verified": True, "decision": "rejected", "salary_expectation": 58000, "interview_notes": "No API work."},
    {"id": "c12", "name": "Luis Beltran", "skills": ["python", "sql", "rest", "webhooks"], "years": 4, "people_tech_years": 2, "verified": True, "decision": "hired", "salary_expectation": 70000, "interview_notes": "Built the time-off coverage tool at his last job."},
]

EMPLOYEES = [
    {"id": "e01", "name": "Maya Reyes", "team": "Support", "manager": "e05", "skill_group": "support", "start": "2025-02-03", "record_updated": "2026-11-20", "performance_rating": 4, "academy_course": "done"},
    {"id": "e02", "name": "Nico Duarte", "team": "Support", "manager": "e05", "skill_group": "support", "start": "2025-06-16", "record_updated": "2026-12-01", "performance_rating": 3, "academy_course": "done"},
    {"id": "e03", "name": "Olga Pinto", "team": "Support", "manager": "e05", "skill_group": "support", "start": "2026-01-12", "record_updated": "2026-06-02", "performance_rating": None, "academy_course": "in_progress"},
    {"id": "e04", "name": "Pablo Nunez", "team": "Engineering", "manager": None, "skill_group": "backend", "start": "2024-09-09", "record_updated": "2026-12-05", "performance_rating": 5, "academy_course": "done"},
    {"id": "e05", "name": "Quinn Arce", "team": "Support", "manager": "e09", "skill_group": "support", "start": "2023-03-20", "record_updated": "2026-12-10", "performance_rating": 4, "academy_course": "done"},
    {"id": "e06", "name": "Rosa Gil", "team": "Engineering", "manager": "e09", "skill_group": "backend", "start": "2025-10-06", "record_updated": "2026-12-09", "performance_rating": 4, "academy_course": "done"},
    {"id": "e07", "name": "Sami Roca", "team": "Engineering", "manager": "e09", "skill_group": "backend", "start": "2026-11-30", "record_updated": "2026-12-02", "performance_rating": None, "academy_course": "not_started"},
    {"id": "e08", "name": "Tomas Vidal", "team": "Sales", "manager": "e09", "skill_group": "sales", "start": "2022-05-02", "record_updated": "2025-08-14", "performance_rating": 3, "academy_course": "done"},
    {"id": "e09", "name": "Uma Lara", "team": "Leadership", "manager": None, "skill_group": "lead", "start": "2021-01-11", "record_updated": "2026-12-12", "performance_rating": 5, "academy_course": "done"},
]

ABSENCES = [
    {"employee": "e02", "from": "2026-12-21", "to": "2026-12-23", "kind": "vacation", "reason": "family trip"},
    {"employee": "e06", "from": "2026-12-22", "to": "2026-12-24", "kind": "vacation", "reason": "personal"},
]

ONBOARDING = {"e07": {"day_offsets": {"welcome_email": 0, "academy_enrol": 0, "tools_access": 1, "buddy_intro": 2, "week1_checkin": 5, "pulse_survey": 14}, "done": ["welcome_email"]}}

SENSITIVE = {"salary_expectation", "interview_notes", "performance_rating", "reason"}
