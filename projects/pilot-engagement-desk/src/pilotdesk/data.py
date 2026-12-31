"""Made-up engagements. No real client, patient or product."""

from datetime import date

TODAY = date(2027, 2, 15)
DATA_LAG_WEEKS = 6

ENGAGEMENTS = [
    {
        "id": "northwind", "client": "Northwind Therapeutics", "pilot": "Find under-diagnosed patients for field teams",
        "start": date(2027, 1, 4), "end": date(2027, 3, 29), "renewal": date(2027, 4, 30), "last_sponsor_meeting": date(2027, 1, 18),
        "metric": {"name": "Flagged accounts the field team confirms", "unit": "%", "baseline": 18, "target": 35, "current": 23},
        "milestones": [
            {"id": "n1", "name": "Cohort definition signed off", "due": date(2027, 1, 15), "done": True},
            {"id": "n2", "name": "First scored account list", "due": date(2027, 1, 29), "done": False},
            {"id": "n3", "name": "Field team feedback round", "due": date(2027, 2, 12), "done": False},
        ],
        "open_ask": "",
    },
    {
        "id": "bluefen", "client": "Bluefen Biosciences", "pilot": "Summarise treatment switching for the brand team",
        "start": date(2026, 12, 7), "end": date(2027, 3, 1), "renewal": date(2027, 6, 30), "last_sponsor_meeting": date(2027, 2, 9),
        "metric": {"name": "Analyst hours per monthly readout", "unit": "h", "baseline": 40, "target": 10, "current": 13},
        "milestones": [
            {"id": "b1", "name": "Baseline hours measured", "due": date(2026, 12, 18), "done": True},
            {"id": "b2", "name": "Draft readout checked by an analyst", "due": date(2027, 1, 22), "done": True},
            {"id": "b3", "name": "Second monthly readout delivered", "due": date(2027, 2, 12), "done": True},
        ],
        "open_ask": "The medical affairs team asked for the same readout for a second therapy.",
    },
    {
        "id": "carrow", "client": "Carrow Pharma", "pilot": "Ask questions of claims data in plain English",
        "start": date(2027, 1, 11), "end": date(2027, 4, 5), "renewal": date(2027, 9, 30), "last_sponsor_meeting": date(2027, 1, 29),
        "metric": {"name": "Test questions answered correctly", "unit": "%", "baseline": 55, "target": 90, "current": 68},
        "milestones": [
            {"id": "c1", "name": "100 test questions agreed", "due": date(2027, 1, 22), "done": True},
            {"id": "c2", "name": "First accuracy report", "due": date(2027, 2, 8), "done": False},
            {"id": "c3", "name": "Ten users trained", "due": date(2027, 3, 1), "done": False},
        ],
        "open_ask": "",
    },
    {
        "id": "elmgate", "client": "Elmgate Health", "pilot": "Early signal of patients stopping therapy",
        "start": date(2027, 2, 1), "end": date(2027, 4, 26), "renewal": date(2027, 12, 31), "last_sponsor_meeting": date(2027, 2, 10),
        "metric": {"name": "Stops predicted at least 30 days ahead", "unit": "%", "baseline": 20, "target": 45, "current": 22},
        "milestones": [
            {"id": "e1", "name": "Data use approval recorded", "due": date(2027, 2, 5), "done": True},
            {"id": "e2", "name": "Cohort counts reviewed", "due": date(2027, 2, 19), "done": False},
        ],
        "open_ask": "",
    },
]

EXAMPLES = {
    "typical": {
        "label": "Field-team targeting, data approval still in review",
        "decision": "Which 50 clinics the field team visits next quarter",
        "sponsor": True, "metric": "Visits that reach an eligible prescriber (%)", "baseline": 22, "target": 35,
        "patients": 4200, "smallest_group": 8, "freshness_weeks": 8, "approval": "in_review", "use": "field",
        "human_review": True, "weeks": 10,
    },
    "ready": {
        "label": "Brand readout, everything agreed",
        "decision": "Whether to move budget to the second-line segment",
        "sponsor": True, "metric": "Analyst hours per readout", "baseline": 40, "target": 12,
        "patients": 18000, "smallest_group": 60, "freshness_weeks": 12, "approval": "approved", "use": "internal",
        "human_review": True, "weeks": 8,
    },
    "risky": {
        "label": "Weekly patient alerts, no sponsor",
        "decision": "",
        "sponsor": False, "metric": "Engagement", "baseline": None, "target": None,
        "patients": 140, "smallest_group": 3, "freshness_weeks": 1, "approval": "not_asked", "use": "patient",
        "human_review": False, "weeks": 26,
    },
}
