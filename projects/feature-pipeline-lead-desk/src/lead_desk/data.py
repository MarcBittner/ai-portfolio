"""Seeded team and task list for a consumer legal-help web app. Fictional."""

STAGES = ["inception", "spec", "build", "review", "qa", "released"]
SLA_DAYS = {"inception": 3, "spec": 3, "build": 6, "review": 2, "qa": 3}

TEAM = {
    "Ana": {"capacity": 11, "can_review": True},
    "Ben": {"capacity": 12, "can_review": True},
    "Chi": {"capacity": 12, "can_review": True},
    "Dev": {"capacity": 10, "can_review": False},
    "Eli": {"capacity": 8, "can_review": False},
}


def t(id, title, stage, owner, reach, effort, days, risk, **kw):
    base = {
        "id": id, "title": title, "stage": stage, "owner": owner, "reach": reach,
        "effort": effort, "days_in_stage": days, "risk": risk, "reviewer": None,
        "spec_done": stage not in ("inception",), "review_done": stage in ("qa", "released"),
        "qa_evidence": stage == "released", "qa_bounces": 0,
    }
    base.update(kw)
    return base


TASKS = [
    t("T1", "Answer-deadline calculator for 12 more states", "spec", "Ana", 210000, 6, 2, "high"),
    t("T2", "Court e-filing retry when the portal times out", "build", "Ben", 90000, 4, 7, "high"),
    t("T3", "Plain-language rewrite of the summons explainer", "inception", "Eli", 380000, 2, 1, "low"),
    t("T4", "Payment-plan letter generator", "review", "Chi", 60000, 5, 4, "high",
      reviewer="Ben", spec_done=True),
    t("T5", "Bootstrap 5 upgrade of the intake form", "build", "Dev", 450000, 3, 2, "low"),
    t("T6", "Document upload: reject scans under 150 dpi", "qa", "Eli", 120000, 3, 4, "med",
      reviewer="Ana", review_done=True, qa_bounces=2),
    t("T7", "SMS reminder before the response deadline", "build", "Ana", 300000, 7, 3, "high"),
    t("T8", "Admin search over case notes", "spec", "Dev", 8000, 5, 5, "low"),
    t("T9", "Fee-waiver eligibility check", "review", "Dev", 150000, 4, 1, "high",
      reviewer="Chi", spec_done=True),
    t("T10", "Spanish version of the answer wizard", "inception", "Chi", 520000, 9, 2, "med"),
    t("T11", "Receipt email after filing", "released", "Ben", 400000, 1, 0, "low", reviewer="Ana"),
    t("T12", "Case timeline export to PDF", "qa", "Ana", 70000, 3, 1, "med", reviewer="Ben", review_done=True),
]

PAST_BUGS = [
    {"id": "B1", "symptom": "Deadline shown one day late for some users",
     "evidence": ["Only users who signed up near midnight", "Server timezone is UTC, court is local", "Calculator uses date of signup in UTC"],
     "root_cause": "Business-day math ran in UTC, not the court's timezone", "fix_class": "timezone"},
    {"id": "B2", "symptom": "Filing marked sent but court never received it",
     "evidence": ["Portal returned 200 with an error page", "Retry job treats any 200 as success"],
     "root_cause": "Success was judged by status code, not by the filing receipt number", "fix_class": "false success"},
]
