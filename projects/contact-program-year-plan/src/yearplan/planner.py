"""Makes next year's plan."""

CHOICES = ("fundraising", "admissions", "both")


def make(records, choice):
    return {"money": [], "total_plan": 0, "total_budget": 0, "steps": [], "losing": [], "extra_year": False,
            "questions": [], "refused": []}
