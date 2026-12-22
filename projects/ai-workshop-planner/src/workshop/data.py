CLIENT = "Harbor Supply Co., a 60-person wholesale distributor that runs on an ERP and a CRM"

SENSITIVITY = {
    "public": "Public",
    "internal": "Internal",
    "confidential": "Confidential business data",
    "personal": "Personal or payroll data",
}

USE_CASES = [
    {"id": "quote-followup", "team": "Sales", "name": "Draft follow-ups to open quotes", "need": "Quotes sit in the CRM for weeks because nobody has time to write the follow-up.", "people": 8, "per_week": 15, "minutes": 12, "effort": "low", "sensitivity": "internal", "output": "a short follow-up email"},
    {"id": "ar-reminders", "team": "Finance", "name": "Write overdue-invoice reminders", "need": "Aged receivables are chased late and the tone varies by person.", "people": 3, "per_week": 30, "minutes": 8, "effort": "low", "sensitivity": "confidential", "output": "a reminder email with the invoice facts"},
    {"id": "case-summary", "team": "Customer service", "name": "Summarise a long support case before hand-off", "need": "The next person rereads the whole thread to find out what was promised.", "people": 6, "per_week": 20, "minutes": 10, "effort": "low", "sensitivity": "internal", "output": "a five-line summary with promises and next step"},
    {"id": "po-exceptions", "team": "Operations", "name": "Explain purchase-order mismatches", "need": "Buyers compare PO, receipt and invoice by hand to find why they differ.", "people": 4, "per_week": 25, "minutes": 15, "effort": "medium", "sensitivity": "confidential", "output": "a table of differences and likely causes"},
    {"id": "job-posts", "team": "HR", "name": "Draft job descriptions", "need": "Each opening starts from a blank page.", "people": 2, "per_week": 2, "minutes": 45, "effort": "low", "sensitivity": "public", "output": "a job description draft"},
    {"id": "review-notes", "team": "HR", "name": "Turn review notes into performance feedback", "need": "Managers put reviews off because writing them takes an evening.", "people": 9, "per_week": 1, "minutes": 40, "effort": "medium", "sensitivity": "personal", "output": "balanced written feedback"},
]

AUDIENCES = {
    "executive": {"label": "Executive briefing", "minutes": 45, "agenda": [(10, "Where AI pays off in {team}, and where it does not"), (15, "Live demo: {name}"), (10, "Risk, data rules and who signs off"), (10, "Decide the pilot: owner, measure, review date")], "takeaway": "Name one owner and one measure for the pilot before the meeting ends."},
    "manager": {"label": "Manager workshop", "minutes": 60, "agenda": [(10, "Pick the task your team repeats most"), (15, "Live demo: {name}"), (20, "Map the new workflow: who drafts, who checks, who sends"), (15, "Coaching plan and adoption measure")], "takeaway": "Write down who checks the AI draft before it leaves your team."},
    "team": {"label": "Team hands-on session", "minutes": 90, "agenda": [(10, "Data rules: what never goes into a prompt"), (15, "Live demo: {name}"), (40, "Practice in pairs on made-up records"), (15, "Check each other's answers for errors"), (10, "Each person commits to one task this week")], "takeaway": "Use it on one real task this week and bring the result to office hours."},
    "enduser": {"label": "End-user webinar", "minutes": 30, "agenda": [(5, "What the tool may and may not be given"), (10, "Live demo: {name}"), (10, "Try the practice prompt"), (5, "Where to ask for help")], "takeaway": "Read every line before you send it. You own the result."},
}

TOOLS = {
    "copilot": "Microsoft Copilot",
    "chatgpt": "ChatGPT Enterprise",
    "claude": "Claude",
}

TEAMS = [
    {"team": "Sales", "seats": 8, "week1": 7, "week4": 7, "confidence": 4.3, "hours_saved": 11, "wrong_answers": 1},
    {"team": "Finance", "seats": 3, "week1": 3, "week4": 3, "confidence": 3.8, "hours_saved": 6, "wrong_answers": 4},
    {"team": "Customer service", "seats": 6, "week1": 5, "week4": 2, "confidence": 3.6, "hours_saved": 2, "wrong_answers": 0},
    {"team": "Operations", "seats": 4, "week1": 3, "week4": 3, "confidence": 2.4, "hours_saved": 3, "wrong_answers": 1},
]

SAMPLE_PROMPT = "Write an email to jane.doe@acme-hardware.com about invoice 10482 for $8,450.00. Her card 4111 1111 1111 1111 was declined."
